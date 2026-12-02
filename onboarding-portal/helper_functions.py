from io import BytesIO
from openpyxl import load_workbook
import re


def shorten_names(uploaded_file):
    possible_names = [
        "tenant name",
        "tenant names",
        "tenants name",
        "tenants names",
        "tenant(s) name",
        "landlord name",
        "landlord names",
        "landlords name",
        "landlords names",
        "landlord(s) name"
    ]

    titles_to_skip = {"miss", "ms", "mrs", "mr", "dr"}

    # Load workbook
    workbook = load_workbook(BytesIO(uploaded_file.getvalue()))
    sheet = workbook.active

    # Get headers
    headers = [cell.value for cell in sheet[1]]

    # Find matching columns
    target_columns = []

    for column_index, header in enumerate(headers, start=1):
        if isinstance(header, str):
            normalized = header.strip().lower()

            if any(name in normalized for name in possible_names):
                target_columns.append(column_index)

    # Fallback to column C if nothing found
    if not target_columns:
        target_columns = [3]

    # Process target columns
    for column_index in target_columns:

        for row in range(2, sheet.max_row + 1):
            cell = sheet.cell(row=row, column=column_index)
            value = cell.value

            if not isinstance(value, str) or not value.strip():
                continue

            # Only shorten names longer than 50 characters
            if len(value) <= 50:
                continue

            raw_names = [
                name.strip()
                for name in re.split(
                    r",|\s+and\s+",
                    value,
                    flags=re.IGNORECASE,
                )
                if name.strip()
            ]

            processed = []

            for name in raw_names:
                parts = [
                    p for p in re.split(r"\s+", name)
                    if p
                ]

                if not parts:
                    continue

                # Remove title if present
                if parts[0].lower().rstrip(".") in titles_to_skip:
                    parts.pop(0)

                if not parts:
                    continue

                # Convert "John Smith" -> "J Smith"
                if len(parts) >= 2:
                    processed.append(f"{parts[0][0]} {parts[-1]}")
                else:
                    processed.append(parts[0])

            # Rebuild string
            if len(processed) == 1:
                result = processed[0]

            elif len(processed) == 2:
                result = " and ".join(processed)

            elif len(processed) > 2:
                result = ", ".join(processed[:-1]) + " and " + processed[-1]

            else:
                continue

            # Write result back to sheet
            cell.value = result

    # Return updated workbook
    output = BytesIO()
    workbook.save(output)
    output.seek(0)

    return output