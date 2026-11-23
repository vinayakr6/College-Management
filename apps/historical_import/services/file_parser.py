import csv
import io
import openpyxl
from django.core.exceptions import ValidationError


def clean_cell_value(val):
    """Normalize cell values to clean strings or proper types."""
    if val is None:
        return ""
    if isinstance(val, float) and val.is_integer():
        return str(int(val))
    val_str = str(val).strip()
    return val_str


def parse_file_headers_and_preview(file_obj_or_path, file_format, max_preview=10):
    """
    Parses column headers and first N rows of a CSV or XLSX file.
    Returns:
        dict: {
            'headers': list of str,
            'preview_rows': list of dict,
            'total_estimated_rows': int,
        }
    """
    headers = []
    preview_rows = []
    total_count = 0

    if file_format == 'csv':
        # Support file object or file path
        if hasattr(file_obj_or_path, 'read'):
            content = file_obj_or_path.read()
            if hasattr(file_obj_or_path, 'seek'):
                file_obj_or_path.seek(0)
        else:
            with open(file_obj_or_path, 'rb') as f:
                content = f.read()

        # Try UTF-8 with BOM, then UTF-8, then Latin-1
        text = None
        for enc in ('utf-8-sig', 'utf-8', 'latin-1'):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue

        if text is None:
            raise ValidationError("Unable to decode CSV file. Please ensure it is saved in UTF-8 format.")

        reader = csv.reader(io.StringIO(text))
        all_rows = []
        for row in reader:
            if not row or all(clean_cell_value(c) == "" for c in row):
                continue
            all_rows.append([clean_cell_value(c) for c in row])

        if not all_rows:
            raise ValidationError("The uploaded CSV file contains no data.")

        headers = all_rows[0]
        data_rows = all_rows[1:]
        total_count = len(data_rows)

        for idx, row in enumerate(data_rows[:max_preview], start=1):
            row_dict = {}
            for col_idx, h in enumerate(headers):
                row_dict[h] = row[col_idx] if col_idx < len(row) else ""
            preview_rows.append({'row_number': idx, 'data': row_dict})

    elif file_format == 'xlsx':
        try:
            wb = openpyxl.load_workbook(file_obj_or_path, data_only=True, read_only=True)
            ws = wb.active
        except Exception as e:
            raise ValidationError(f"Error opening Excel file: {str(e)}")

        raw_rows = []
        for row in ws.iter_rows(values_only=True):
            if not row or all(clean_cell_value(c) == "" for c in row):
                continue
            raw_rows.append([clean_cell_value(c) for c in row])

        wb.close()

        if not raw_rows:
            raise ValidationError("The uploaded Excel workbook contains no data.")

        headers = raw_rows[0]
        data_rows = raw_rows[1:]
        total_count = len(data_rows)

        for idx, row in enumerate(data_rows[:max_preview], start=1):
            row_dict = {}
            for col_idx, h in enumerate(headers):
                row_dict[h] = row[col_idx] if col_idx < len(row) else ""
            preview_rows.append({'row_number': idx, 'data': row_dict})

    else:
        raise ValidationError(f"Unsupported file format '{file_format}'. Use .csv or .xlsx.")

    # Remove empty headers or deduplicate
    clean_headers = []
    seen = {}
    for i, h in enumerate(headers):
        h_clean = h if h else f"Column_{i+1}"
        if h_clean in seen:
            seen[h_clean] += 1
            clean_headers.append(f"{h_clean}_{seen[h_clean]}")
        else:
            seen[h_clean] = 1
            clean_headers.append(h_clean)

    return {
        'headers': clean_headers,
        'preview_rows': preview_rows,
        'total_estimated_rows': total_count
    }


def read_all_rows(file_obj_or_path, file_format):
    """
    Reads all non-empty data rows from CSV or XLSX as a list of dicts.
    Returns:
        headers (list), rows (list of dict with row_number and data)
    """
    info = parse_file_headers_and_preview(file_obj_or_path, file_format, max_preview=1)
    headers = info['headers']

    rows = []
    if file_format == 'csv':
        if hasattr(file_obj_or_path, 'read'):
            if hasattr(file_obj_or_path, 'seek'):
                file_obj_or_path.seek(0)
            content = file_obj_or_path.read()
        else:
            with open(file_obj_or_path, 'rb') as f:
                content = f.read()

        text = None
        for enc in ('utf-8-sig', 'utf-8', 'latin-1'):
            try:
                text = content.decode(enc)
                break
            except UnicodeDecodeError:
                continue

        reader = csv.reader(io.StringIO(text))
        raw_rows = [r for r in reader if r and not all(clean_cell_value(c) == "" for c in r)]
        data_rows = raw_rows[1:]

        for idx, row in enumerate(data_rows, start=2):
            row_dict = {}
            for col_idx, h in enumerate(headers):
                row_dict[h] = clean_cell_value(row[col_idx]) if col_idx < len(row) else ""
            rows.append({'row_number': idx, 'data': row_dict})

    elif file_format == 'xlsx':
        wb = openpyxl.load_workbook(file_obj_or_path, data_only=True, read_only=True)
        ws = wb.active
        raw_rows = [r for r in ws.iter_rows(values_only=True) if r and not all(clean_cell_value(c) == "" for c in r)]
        wb.close()
        data_rows = raw_rows[1:]

        for idx, row in enumerate(data_rows, start=2):
            row_dict = {}
            for col_idx, h in enumerate(headers):
                row_dict[h] = clean_cell_value(row[col_idx]) if col_idx < len(row) else ""
            rows.append({'row_number': idx, 'data': row_dict})

    return headers, rows
