import random
import unittest

from port_medium import baud


def garble(n, seed=1):
    r = random.Random(seed)
    return bytes(r.choice([0x00, 0x80, 0xf0, 0xfe, 0xff, 0xe0, 0x78, 0x1c, 0x86]) for _ in range(n))


class FakeSerial:
    """Speaks clearly at `true`, noise everywhere else, nothing at all if silent."""
    def __init__(self, true=9600, silent=False, text=b"distance: 23 cm\r\n"):
        self.true, self.silent, self.text, self.baud, self.resets = true, silent, text, None, 0

    def set_baud(self, b):
        self.baud = b

    def flush_input(self):
        pass

    def reset(self):
        self.resets += 1

    def read_for(self, s):
        if self.silent:
            return b""
        return self.text * 4 if self.baud == self.true else garble(40, self.baud)


class Score(unittest.TestCase):
    def test_text_scores_high(self):
        self.assertGreater(baud.score(b"I (312) balancer: mpu6050 ok\r\nangle=+1.82\r\n"), 0.95)

    def test_turkish_utf8_is_text(self):
        self.assertGreater(baud.score("sıcaklık: 23 °C, nem: %41\r\n".encode()), 0.9)

    def test_ansi_colored_esp_idf_logs_are_text(self):
        self.assertGreater(baud.score(b"\x1b[0;32mI (312) wifi: connected\x1b[0m\r\n"), 0.85)

    def test_noise_scores_low(self):
        self.assertLess(baud.score(garble(200)), 0.3)

    def test_punctuation_soup_scores_low(self):
        self.assertLess(baud.score(b"~|}{`^~~|}|~^`{{|~}^" * 5), 0.5)

    def test_empty(self):
        self.assertEqual(baud.score(b""), 0.0)


class Probe(unittest.TestCase):
    def test_finds_9600(self):
        v = baud.probe(FakeSerial(9600), patience=0)
        self.assertEqual((v.baud, v.confident, v.silent), (9600, True, False))

    def test_stops_early_on_first_clear_answer(self):
        v = baud.probe(FakeSerial(115200), patience=0)
        self.assertEqual(len(v.tries), 1)

    def test_74880(self):
        self.assertEqual(baud.probe(FakeSerial(74880), patience=0).baud, 74880)

    def test_silence(self):
        v = baud.probe(FakeSerial(silent=True), patience=0)
        self.assertTrue(v.silent)
        self.assertIsNone(v.baud)

    def test_reset_each_try(self):
        s = FakeSerial(9600)
        baud.probe(s, patience=0, reset=True)
        self.assertEqual(s.resets, 2)

    def test_noise_only_is_not_confident(self):
        v = baud.probe(FakeSerial(true=12345), patience=0)
        self.assertFalse(v.confident)
