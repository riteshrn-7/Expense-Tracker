import pandas as pd

from app.services.cleaner import normalise_labels, normalise_text, title_label


def test_normalise_text_trims_collapses_and_blanks_placeholders():
    s = pd.Series(["  Lunch   out ", "N/A", "null", "-", "ok", None])
    out, changed = normalise_text(s)
    assert out.tolist() == ["Lunch out", "", "", "", "ok", ""]
    assert changed == 4  # trimmed one, three placeholders; None was already "missing"


def test_title_label():
    assert title_label("food & DRINK") == "Food & Drink"
    assert title_label("mcdonald's") == "Mcdonald's"
    assert title_label("") == ""


def test_known_acronyms_stay_upper_case():
    assert title_label("upi") == "UPI"
    assert title_label("Net banking via neft") == "Net Banking Via NEFT"
    assert title_label("atm withdrawal") == "ATM Withdrawal"


def test_normalise_labels_merges_case_variants_and_fills_when_asked():
    df = pd.DataFrame(
        {
            "description": [" a  b ", "x", "y", "z"],
            "category": ["food", "FOOD ", "Food", ""],
            "payment_method": ["CARD", "card", "", "Cash"],
        }
    )
    fixes = normalise_labels(df, default_category="Uncategorized")
    assert df["category"].tolist() == ["Food", "Food", "Food", "Uncategorized"]
    assert df["payment_method"].tolist() == ["Card", "Card", "", "Cash"]
    assert df["description"].tolist()[0] == "a b"
    assert fixes["categories_normalised"] == 2  # 'food' and 'FOOD' changed; 'Food' untouched
    assert fixes["missing_category_filled"] == 1
    assert fixes["text_trimmed"] >= 2


def test_missing_categories_stay_blank_by_default():
    df = pd.DataFrame({"description": [""], "category": ["n/a"], "payment_method": [""]})
    fixes = normalise_labels(df)
    assert df["category"].tolist() == [""] and fixes["missing_category_filled"] == 0


def test_custom_default_category():
    df = pd.DataFrame({"description": [""], "category": ["n/a"], "payment_method": [""]})
    normalise_labels(df, default_category="Misc")
    assert df["category"].tolist() == ["Misc"]
