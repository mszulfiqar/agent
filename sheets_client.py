
import gspread
from pathlib import Path
from functools import lru_cache

BASE_DIR = Path(__file__).parent

CREDENTIALS_FILE = (
    BASE_DIR / "credentials" / "google-service-account.json"
)

SPREADSHEET_ID = "19pCGKmmxMJBcYdeElUFMBflZOBc8CczNWDnx3_aaMPs"


@lru_cache(maxsize=1)
def connect_to_sheets():
    """
    Connect once and reuse the spreadsheet object.
    """
    if not CREDENTIALS_FILE.exists():
        raise FileNotFoundError(
            f"Google credentials not found: {CREDENTIALS_FILE}"
        )

    client = gspread.service_account(
        filename=str(CREDENTIALS_FILE)
    )

    spreadsheet = client.open_by_key(SPREADSHEET_ID)

    return spreadsheet


@lru_cache(maxsize=None)
def get_worksheet(tab_name):
    """
    Reuse worksheet objects instead of repeatedly fetching metadata.
    """
    spreadsheet = connect_to_sheets()
    return spreadsheet.worksheet(tab_name)


if __name__ == "__main__":
    spreadsheet = connect_to_sheets()

    print("Google Sheets connection successful!")
    print("Spreadsheet:", spreadsheet.title)

    print("\nAvailable CRM tabs:")

    for worksheet in spreadsheet.worksheets():
        print(
            f"- {worksheet.title}: "
            f"{worksheet.row_count} rows, "
            f"{worksheet.col_count} columns"
        )
