import unittest

from agent_ready_lab.fetch import decode_body


class TestDecodeBody(unittest.TestCase):
    def test_utf8_header(self):
        text, declared, codec = decode_body("こんにちは".encode("utf-8"), "text/html; charset=utf-8")
        self.assertEqual(text, "こんにちは")
        self.assertEqual(declared, "utf-8")

    def test_shift_jis_meta(self):
        body = '<meta charset="Shift_JIS">'.encode("ascii") + "こんにちは".encode("cp932")
        text, declared, codec = decode_body(body, "text/html")
        self.assertIn("こんにちは", text)
        self.assertEqual(codec, "cp932")

    def test_no_declaration_defaults_utf8(self):
        text, declared, codec = decode_body("hello".encode("ascii"), "text/html")
        self.assertEqual(text, "hello")
        self.assertEqual(codec, "utf-8")


if __name__ == "__main__":
    unittest.main()
