from app.services.schema import map_columns, normalise_header


def test_normalise_header_handles_case_bom_and_separators():
    assert normalise_header("\ufeffTransaction_Date ") == "transaction date"
    assert normalise_header("Payment-Method") == "payment method"


def test_map_columns_uses_aliases():
    mapping, ignored = map_columns(
        ["Transaction Date", "Cost", "Type", "Notes", "Paid By", "Receipt #"]
    )
    assert mapping == {
        "Transaction Date": "date",
        "Cost": "amount",
        "Type": "category",
        "Notes": "description",
        "Paid By": "payment_method",
    }
    assert ignored == ["Receipt #"]


def test_first_match_wins_and_duplicates_are_ignored():
    mapping, ignored = map_columns(["Amount", "Cost", "Date"])
    assert mapping == {"Amount": "amount", "Date": "date"}
    assert ignored == ["Cost"]


def test_non_string_headers():
    mapping, _ = map_columns([0, "date"])
    assert mapping == {"date": "date"}
