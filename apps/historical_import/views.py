import os
import csv
import io
import openpyxl
from django.db import transaction
from django.utils import timezone
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse, reverse_lazy
from django.views.generic import ListView, DetailView, View, TemplateView
from django.contrib import messages
from django.http import HttpResponse, Http404
from django.core.paginator import Paginator

from apps.accounts.permissions import RoleRequiredMixin
from apps.accounts.models import Role, log_audit_event
from apps.historical_import.models import (
    ImportBatch, ImportBatchRow, HistoricalProvenanceRecord,
    ManualHistoricalRecord, ImportType, ImportBatchStatus, RowStatus
)
from apps.historical_import.forms import (
    ImportUploadForm, ColumnMappingForm, BatchCommitForm, ManualHistoricalRecordForm
)
from apps.historical_import.services.file_parser import (
    parse_file_headers_and_preview
)
from apps.historical_import.services.column_mapper import (
    SCHEMA_DEFINITIONS, auto_map_columns, validate_column_mapping
)
from apps.historical_import.services.importer import (
    run_dry_run, commit_batch, generate_error_csv_response
)


MIGRATION_ROLES = (
    Role.SUPER_ADMIN,
    Role.PRINCIPAL,
    Role.HOD,
    Role.IQAC_NBA,
    Role.EXAM_CELL,
)

AUDIT_ROLES = MIGRATION_ROLES + (Role.AUDITOR,)


class ImportBatchListView(RoleRequiredMixin, ListView):
    """
    Overview of all historical data migration batches with status filters and metrics.
    """
    model = ImportBatch
    template_name = 'historical_import/batch_list.html'
    context_object_name = 'batches'
    paginate_by = 15
    allowed_roles = AUDIT_ROLES

    def get_queryset(self):
        qs = ImportBatch.objects.select_related('scheme', 'program', 'academic_year', 'created_by')
        import_type = self.request.GET.get('type')
        status = self.request.GET.get('status')
        search = self.request.GET.get('q')

        if import_type:
            qs = qs.filter(import_type=import_type)
        if status:
            qs = qs.filter(status=status)
        if search:
            qs = qs.filter(title__icontains=search) | qs.filter(batch_id__icontains=search)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['import_types'] = ImportType.choices
        ctx['status_choices'] = ImportBatchStatus.choices
        ctx['selected_type'] = self.request.GET.get('type', '')
        ctx['selected_status'] = self.request.GET.get('status', '')
        ctx['search_query'] = self.request.GET.get('q', '')

        # High-level statistics
        ctx['total_batches'] = ImportBatch.objects.count()
        ctx['committed_batches'] = ImportBatch.objects.filter(
            status__in=[ImportBatchStatus.COMMITTED, ImportBatchStatus.PARTIALLY_COMMITTED]
        ).count()
        ctx['total_records_migrated'] = sum(
            ImportBatch.objects.values_list('imported_rows', flat=True)
        )
        ctx['total_provenance_count'] = HistoricalProvenanceRecord.objects.count()
        return ctx


class ImportUploadView(RoleRequiredMixin, View):
    """
    Step 1: Upload historical CSV/Excel file, specify batch metadata and target scheme.
    """
    allowed_roles = MIGRATION_ROLES
    template_name = 'historical_import/upload.html'

    def get(self, request):
        form = ImportUploadForm()
        return render(request, self.template_name, {'form': form})

    def post(self, request):
        form = ImportUploadForm(request.POST, request.FILES)
        if not form.is_valid():
            return render(request, self.template_name, {'form': form})

        f = form.cleaned_data['file']
        ext = os.path.splitext(f.name)[1].lower().replace('.', '')

        batch = ImportBatch.objects.create(
            title=form.cleaned_data['title'],
            import_type=form.cleaned_data['import_type'],
            source_filename=f.name,
            file_format=ext,
            uploaded_file=f,
            scheme=form.cleaned_data['scheme'],
            program=form.cleaned_data['program'],
            academic_year=form.cleaned_data['academic_year'],
            notes=form.cleaned_data['notes'],
            created_by=request.user,
            status=ImportBatchStatus.PENDING
        )

        log_audit_event(
            action='HISTORICAL_IMPORT_UPLOAD',
            user=request.user,
            request=request,
            model_name='ImportBatch',
            object_id=batch.batch_id,
            object_repr=str(batch),
            details=f"Uploaded {f.name} for {batch.get_import_type_display()} under scheme {batch.scheme.name if batch.scheme else 'Unspecified'}."
        )

        messages.success(request, f"Batch '{batch.batch_id}' created successfully. Please confirm column mapping.")
        return redirect('historical_import:batch_mapping', pk=batch.pk)


class ImportMappingView(RoleRequiredMixin, View):
    """
    Step 2: Preview file structure, map spreadsheet columns to application fields,
    and verify scheme/framework compatibility (11-PO vs 12-PO).
    """
    allowed_roles = MIGRATION_ROLES
    template_name = 'historical_import/mapping.html'

    def get(self, request, pk):
        batch = get_object_or_404(ImportBatch, pk=pk)
        preview_info = parse_file_headers_and_preview(batch.uploaded_file.path, batch.file_format, max_preview=5)
        headers = preview_info['headers']

        form = ColumnMappingForm(
            import_type=batch.import_type,
            file_headers=headers,
            initial_mapping=batch.mapping_config or None
        )

        return render(request, self.template_name, {
            'batch': batch,
            'form': form,
            'headers': headers,
            'preview_rows': preview_info['preview_rows'],
            'total_estimated_rows': preview_info['total_estimated_rows'],
            'schema_info': SCHEMA_DEFINITIONS.get(batch.import_type, {})
        })

    def post(self, request, pk):
        batch = get_object_or_404(ImportBatch, pk=pk)
        preview_info = parse_file_headers_and_preview(batch.uploaded_file.path, batch.file_format, max_preview=5)
        headers = preview_info['headers']

        form = ColumnMappingForm(
            request.POST,
            import_type=batch.import_type,
            file_headers=headers
        )

        if not form.is_valid():
            messages.error(request, "Please rectify errors in the column mapping form.")
            return render(request, self.template_name, {
                'batch': batch,
                'form': form,
                'headers': headers,
                'preview_rows': preview_info['preview_rows'],
                'total_estimated_rows': preview_info['total_estimated_rows'],
                'schema_info': SCHEMA_DEFINITIONS.get(batch.import_type, {})
            })

        mapping_config = form.cleaned_data
        is_valid, missing = validate_column_mapping(batch.import_type, mapping_config)
        if not is_valid:
            for field in missing:
                messages.error(request, f"Mandatory field '{field}' must be mapped.")
            return render(request, self.template_name, {
                'batch': batch,
                'form': form,
                'headers': headers,
                'preview_rows': preview_info['preview_rows'],
                'total_estimated_rows': preview_info['total_estimated_rows'],
                'schema_info': SCHEMA_DEFINITIONS.get(batch.import_type, {})
            })

        batch.mapping_config = mapping_config
        batch.status = ImportBatchStatus.MAPPED
        batch.save(update_fields=['mapping_config', 'status'])

        messages.success(request, "Column mapping verified. Proceeding to dry-run validation.")
        return redirect('historical_import:batch_dry_run', pk=batch.pk)


class ImportDryRunView(RoleRequiredMixin, View):
    """
    Step 3: Execute dry-run validation, identify duplicates, errors, and warnings,
    and display detailed preview before committing.
    """
    allowed_roles = MIGRATION_ROLES
    template_name = 'historical_import/dry_run.html'

    def get(self, request, pk):
        batch = get_object_or_404(ImportBatch, pk=pk)

        # Execute or re-execute dry run
        try:
            batch = run_dry_run(batch)
        except Exception as e:
            messages.error(request, f"Dry-run validation error: {str(e)}")
            return redirect('historical_import:batch_mapping', pk=batch.pk)

        commit_form = BatchCommitForm()

        # Fetch preview of rows
        all_rows = batch.rows.all()
        error_rows = batch.rows.filter(status=RowStatus.ERROR)[:20]
        duplicate_rows = batch.rows.filter(status=RowStatus.DUPLICATE)[:20]
        valid_rows = batch.rows.filter(status=RowStatus.VALID)[:10]

        return render(request, self.template_name, {
            'batch': batch,
            'commit_form': commit_form,
            'error_rows': error_rows,
            'duplicate_rows': duplicate_rows,
            'valid_rows': valid_rows,
        })


class ImportCommitView(RoleRequiredMixin, View):
    """
    Step 4: Safe commit of validated historical records into the database.
    Creates provenance lineage for institutional accreditation evidence.
    """
    allowed_roles = MIGRATION_ROLES

    def post(self, request, pk):
        batch = get_object_or_404(ImportBatch, pk=pk)
        form = BatchCommitForm(request.POST)

        if not form.is_valid():
            messages.error(request, "You must confirm the import authorization checkbox.")
            return redirect('historical_import:batch_dry_run', pk=batch.pk)

        allow_partial = form.cleaned_data.get('allow_partial', True)

        try:
            batch = commit_batch(
                batch,
                user=request.user,
                request=request,
                partial_allowed=allow_partial
            )
            messages.success(
                request,
                f"Successfully committed migration batch '{batch.batch_id}': {batch.imported_rows} records imported, {batch.skipped_rows} skipped."
            )
        except Exception as e:
            messages.error(request, f"Batch commit aborted: {str(e)}")
            return redirect('historical_import:batch_dry_run', pk=batch.pk)

        return redirect('historical_import:batch_detail', pk=batch.pk)


class ImportBatchDetailView(RoleRequiredMixin, DetailView):
    """
    Comprehensive report on an import batch: status, summary, and paginated row list.
    """
    model = ImportBatch
    template_name = 'historical_import/batch_detail.html'
    context_object_name = 'batch'
    allowed_roles = AUDIT_ROLES

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        batch = self.object

        filter_status = self.request.GET.get('row_status', '')
        rows_qs = batch.rows.all()
        if filter_status:
            rows_qs = rows_qs.filter(status=filter_status)

        paginator = Paginator(rows_qs, 25)
        page_number = self.request.GET.get('page')
        ctx['rows_page'] = paginator.get_page(page_number)
        ctx['row_status_filter'] = filter_status
        ctx['row_statuses'] = RowStatus.choices
        ctx['provenance_sample'] = batch.provenance_records.all()[:15]
        return ctx


class ExportErrorLogView(RoleRequiredMixin, View):
    """
    Download a CSV file containing rejected/duplicate rows with clear error reasons.
    """
    allowed_roles = AUDIT_ROLES

    def get(self, request, pk):
        batch = get_object_or_404(ImportBatch, pk=pk)
        return generate_error_csv_response(batch)


class DownloadSampleTemplateView(RoleRequiredMixin, View):
    """
    Generates and downloads a clean sample CSV template for any import type.
    """
    allowed_roles = AUDIT_ROLES

    def get(self, request, import_type):
        if import_type not in SCHEMA_DEFINITIONS:
            raise Http404("Unknown import type.")

        meta = SCHEMA_DEFINITIONS[import_type]
        output = io.StringIO()
        writer = csv.writer(output)

        field_names = list(meta['fields'].keys())
        writer.writerow(field_names)

        # Write sample row
        sample_rows = {
            ImportType.STUDENTS: [
                '1VA18CS001', 'Arjun', 'Kumar', 'CSE', '2018', '2018', '2018', 'A', 'KCET', 'GM', 'arjun@vtu.edu', '9876543210', '8'
            ],
            ImportType.COURSES: [
                '18CS51', 'Management and Entrepreneurship', 'CSE', '2018', '5', 'THEORY', '3.0', '3', '0', '0', '40', '60'
            ],
            ImportType.CO_PO_MAPPINGS: [
                '18CS51', 'CO1', 'Understand principles of management in IT industry', 'UNDERSTAND', '60.0', 'PO1', '3', 'PSO1'
            ],
            ImportType.EXAM_RESULTS: [
                '1VA18CS001', '18CS51', '2021-2022', '5', '36', '52', 'A', 'PASS'
            ],
            ImportType.FACULTY_ASSIGNMENTS: [
                'EMP001', 'Dr. Ramesh Sharma', '18CS51', '2021-2022', '5', 'A', 'True'
            ]
        }

        if import_type in sample_rows:
            writer.writerow(sample_rows[import_type])

        response = HttpResponse(output.getvalue(), content_type='text/csv')
        response['Content-Disposition'] = f'attachment; filename="sample_template_{import_type.lower()}.csv"'
        return response


class ManualHistoricalRecordView(RoleRequiredMixin, View):
    """
    Authorized manual entry interface for exceptional historical records (Section 5.10).
    """
    allowed_roles = MIGRATION_ROLES
    template_name = 'historical_import/manual_entry.html'

    def get(self, request):
        form = ManualHistoricalRecordForm()
        recent_records = ManualHistoricalRecord.objects.select_related('scheme', 'academic_year', 'entered_by')[:20]
        return render(request, self.template_name, {
            'form': form,
            'recent_records': recent_records
        })

    def post(self, request):
        form = ManualHistoricalRecordForm(request.POST)
        if not form.is_valid():
            recent_records = ManualHistoricalRecord.objects.select_related('scheme', 'academic_year', 'entered_by')[:20]
            return render(request, self.template_name, {
                'form': form,
                'recent_records': recent_records
            })

        record = form.save(commit=False)
        record.entered_by = request.user
        record.save()

        log_audit_event(
            action='MANUAL_HISTORICAL_RECORD_CREATE',
            user=request.user,
            request=request,
            model_name='ManualHistoricalRecord',
            object_id=str(record.pk),
            object_repr=str(record),
            details=f"Authorized manual entry for {record.entity_identifier}: {record.justification}"
        )

        messages.success(request, f"Manual historical record '{record.entity_identifier}' created successfully.")
        return redirect('historical_import:manual_entry')


class ProvenanceAuditView(RoleRequiredMixin, ListView):
    """
    Institutional provenance explorer for accreditation auditors and IQAC coordinators.
    Trace any student, course, or outcome back to its original historical file & row.
    """
    model = HistoricalProvenanceRecord
    template_name = 'historical_import/provenance_list.html'
    context_object_name = 'records'
    paginate_by = 30
    allowed_roles = AUDIT_ROLES

    def get_queryset(self):
        qs = HistoricalProvenanceRecord.objects.select_related('batch', 'imported_by')
        q = self.request.GET.get('q')
        model = self.request.GET.get('model')

        if q:
            qs = qs.filter(target_object_id__icontains=q) | qs.filter(target_repr__icontains=q) | qs.filter(source_filename__icontains=q)
        if model:
            qs = qs.filter(target_model=model)

        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx['search_query'] = self.request.GET.get('q', '')
        ctx['selected_model'] = self.request.GET.get('model', '')
        ctx['models_list'] = HistoricalProvenanceRecord.objects.values_list('target_model', flat=True).distinct()
        return ctx
