"""
CSV Export service for NBA SAR tables and audit reports.
Supports Table 3.1.3 (Program Articulation Matrix), Table 3.2.2 (CO Attainment),
Table 3.3.2 (PO/PSO Attainment), and Missing Data Logs.
"""

import csv
import io
from django.http import HttpResponse


def export_sar_table_csv(snapshot, table_name):
    """
    Generates a downloadable CSV HttpResponse for a specific table in a SARDraftSnapshot.
    table_name choices:
    - 'table_3_1_3': Program Articulation Matrix
    - 'table_3_2_2': CO Attainment Records
    - 'table_3_3_2': PO/PSO Attainment Summary
    - 'warnings': Missing Data Warnings
    """
    table_data = snapshot.table_data or {}
    response = HttpResponse(content_type='text/csv')
    clean_title = snapshot.title.replace(' ', '_').lower()

    if table_name == 'table_3_1_3':
        filename = f"{clean_title}_table_3_1_3_program_matrix.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)

        headers = ['Course Code', 'Course Title'] + table_data.get('all_headers', [])
        writer.writerow(headers)

        for row in table_data.get('table_3_1_3', []):
            line = [row.get('course_code'), row.get('course_title')]
            mappings = row.get('mappings', {})
            for h in table_data.get('all_headers', []):
                line.append(mappings.get(h, '-'))
            writer.writerow(line)

        # Average row
        avg_row = ['Average Articulation', '']
        avg_mappings = table_data.get('table_3_1_3_averages', {})
        for h in table_data.get('all_headers', []):
            avg_row.append(avg_mappings.get(h, '-'))
        writer.writerow(avg_row)

    elif table_name == 'table_3_2_2':
        filename = f"{clean_title}_table_3_2_2_co_attainment.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)

        writer.writerow([
            'Course Code', 'Course Title', 'Academic Year', 'Semester', 'Section',
            'Calculation Status', 'Average CO Attainment', 'Target Benchmark', 'Attainment Met'
        ])

        for row in table_data.get('table_3_2_2', []):
            writer.writerow([
                row.get('course_code'),
                row.get('course_title'),
                row.get('academic_year'),
                row.get('semester'),
                row.get('section'),
                row.get('status'),
                row.get('average_co_attainment'),
                row.get('target_benchmark'),
                'YES' if row.get('is_attained') else 'NO'
            ])

    elif table_name == 'table_3_3_2':
        filename = f"{clean_title}_table_3_3_2_po_attainment.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)

        t332 = table_data.get('table_3_3_2', {})
        all_h = t332.get('headers', [])

        # Header
        writer.writerow(['Course Code', 'Course Title'] + all_h)

        for crow in t332.get('course_rows', []):
            line = [crow.get('course_code'), crow.get('course_title')]
            atts = crow.get('attainments', {})
            for h in all_h:
                line.append(atts.get(h, '-'))
            writer.writerow(line)

        # Direct row
        d_row = ['Direct PO Attainment (80%)', '']
        d_atts = t332.get('direct_attainment', {})
        for h in all_h:
            d_row.append(d_atts.get(h, '-'))
        writer.writerow(d_row)

        # Indirect row
        ind_row = ['Indirect PO Attainment (20%)', '']
        ind_atts = t332.get('indirect_attainment', {})
        for h in all_h:
            ind_row.append(ind_atts.get(h, '-'))
        writer.writerow(ind_row)

        # Overall row
        ov_row = ['Overall Program PO Attainment', '']
        ov_atts = t332.get('overall_attainment', {})
        for h in all_h:
            ov_row.append(ov_atts.get(h, '-'))
        writer.writerow(ov_row)

        # Target Benchmark row
        tgt_row = ['Target Benchmark', ''] + [t332.get('target_benchmark', 2.50)] * len(all_h)
        writer.writerow(tgt_row)

        # Attainment Gap row
        gap_row = ['Attainment Gap', '']
        gap_atts = t332.get('attainment_gap', {})
        for h in all_h:
            gap_row.append(gap_atts.get(h, '-'))
        writer.writerow(gap_row)

    else:
        # Export missing data warnings
        filename = f"{clean_title}_missing_data_warnings.csv"
        response['Content-Disposition'] = f'attachment; filename="{filename}"'
        writer = csv.writer(response)
        writer.writerow(['Warning Code', 'Severity', 'Title', 'Details'])
        for w in snapshot.missing_data_warnings or []:
            writer.writerow([
                w.get('code'),
                w.get('severity'),
                w.get('title'),
                w.get('details')
            ])

    return response
