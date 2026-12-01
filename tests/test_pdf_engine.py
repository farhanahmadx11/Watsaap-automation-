import unittest
from core.number_validator import normalize_indian_mobile, extract_number_candidates
from core.pdf_classifier import classify_document
from core.number_detector import detect_recipient_numbers

class NumberValidationTests(unittest.TestCase):
    def test_plain_mobile(self):
        result = normalize_indian_mobile("9876543210")
        self.assertTrue(result.valid)
        self.assertEqual(result.normalized, "9876543210")

    def test_country_prefix_and_separators(self):
        result = normalize_indian_mobile("+91 98765-43210")
        self.assertTrue(result.valid)
        self.assertEqual(result.normalized, "9876543210")

    def test_invalid_start_digit(self):
        self.assertFalse(normalize_indian_mobile("5876543210").valid)

    def test_line_wrapped_number(self):
        candidates = extract_number_candidates("Mobile: +91 98765-\n43210")
        self.assertEqual([x.normalized for x in candidates], ["9876543210"])

class ClassificationTests(unittest.TestCase):
    def test_credit_note(self):
        self.assertEqual(classify_document("CREDIT NOTE No. 12")[0], "CREDIT_NOTE")

    def test_statement_ledger_account(self):
        self.assertEqual(classify_document("JAISWAL VASTRALAYA Ledger Account")[0], "STATEMENT")

class StrictRecipientDetectionTests(unittest.TestCase):
    def test_invoice_reads_only_buyer_contact_and_ignores_consignee_and_company(self):
        text = """Company Contact : 7081384688 8860529688, 9044698935
Buyer (Bill to)                                                   Consignee (Ship to)
SHYAM DRESSES                                                     SHYAM DRESSES
Contact :                       9336688410                        Contact :                       9336688410
Invoice No. INV-1
"""
        result = detect_recipient_numbers(text)
        self.assertEqual([x.number for x in result.candidates], ["9336688410"])
        self.assertEqual(result.candidates[0].source_section, "BUYER CONTACT")

    def test_multiple_buyer_numbers_are_all_delivery_targets(self):
        text = """Buyer (Bill to)                                                  Consignee (Ship to)
KIDS SHOPPE                                                       KIDS SHOPPE
Contact :                       7275800145, 9452996072           Contact :                        7275800145, 9452996072
Credit Note No. 451
"""
        result = detect_recipient_numbers(text)
        self.assertEqual({x.number for x in result.candidates}, {"7275800145", "9452996072"})
        self.assertEqual(result.status, "READY_FOR_REVIEW")
        self.assertIsNone(result.selected_number)  # multiple targets; no single-number selection

    def test_consignee_is_never_fallback(self):
        text = """Buyer (Bill to)                                                  Consignee (Ship to)
ABC TRADERS                                                       ABC TRADERS
Contact :                                                        Contact :                        9988776655
Invoice No. INV-2
"""
        result = detect_recipient_numbers(text)
        self.assertEqual(result.status, "NO_RECIPIENT")
        self.assertEqual(result.candidates, [])

    def test_ledger_reads_only_party_tel_no_and_ignores_company_header(self):
        text = """My Clothing Co.
Contact : (ACC-7081384688)8860529688,9044698935
JAISWAL VASTRALAYA
Ledger Account
Tel. No. : +91-7897469816, 8127733473
Company UPI: 8860529688
"""
        result = detect_recipient_numbers(text)
        self.assertEqual({x.number for x in result.candidates}, {"7897469816", "8127733473"})
        self.assertTrue(all(x.source_section == "PARTY TEL. NO." for x in result.candidates))

    def test_own_numbers_filtered_from_allowed_field(self):
        text = "Buyer (Bill to)                         Consignee (Ship to)\nContact : 9876543210                  Contact : 9876543210"
        result = detect_recipient_numbers(text, own_numbers=["9876543210"])
        self.assertEqual(result.status, "NO_RECIPIENT")

    def test_no_broad_search(self):
        result = detect_recipient_numbers("Company Contact: 9876543210\nPhone: 9988776655")
        self.assertEqual(result.status, "NO_RECIPIENT")

if __name__ == "__main__":
    unittest.main()
