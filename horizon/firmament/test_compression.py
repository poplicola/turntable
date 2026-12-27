"""Shared escape cells preserve geometry within a fixed bank transfer."""
import unittest
import numpy as np
from . import land


def decode(page, dictionary):
    raw = np.frombuffer(page, np.uint8)
    planes = np.unpackbits(np.frombuffer(page[640:], np.uint8)).reshape(-1, 8, 2, 8)
    book = np.concatenate((dictionary, planes[:, :, 0] + 2 * planes[:, :, 1]))
    ids = (raw[:320].astype(int) + 128) % 256
    flips = ((raw[320:640] >> 5) & 3).astype(int)
    return land._mirrors(book)[ids + len(book) * flips].reshape(320, 8, 8)


class EscapeSharing(unittest.TestCase):
    def test_reflected_duplicates_share_one_slot(self):
        book = np.zeros((240, 8, 8), np.uint8)
        patterns = np.zeros((320, 8, 8), np.uint8)
        shape = np.zeros((8, 8), np.uint8)
        shape[1:7, 1:3] = 3
        shape[6, 2:7] = 2
        for i in range(40):
            patterns[i] = land._mirrors(shape[None])[i % 4].reshape(8, 8)
        attrs = np.full(320, 3, np.uint8)
        page = land._shared_compress(patterns, attrs, book, np.zeros(320, int), np.zeros(320, int))[0]
        self.assertEqual(len(page), 896)
        np.testing.assert_array_equal(decode(page, book), patterns)
        self.assertEqual(len(set(page[:40])), 1)
        self.assertEqual(set(np.frombuffer(page, np.uint8)[320:640] & 15), {11})

    def test_unused_escape_slots_are_zero_padded(self):
        patterns = np.zeros((320, 8, 8), np.uint8)
        book = np.zeros((240, 8, 8), np.uint8)
        page = land._shared_compress(patterns, np.full(320, 3, np.uint8), book,
                                     np.zeros(320, int), np.zeros(320, int))[0]
        self.assertEqual(len(page), 896)
        np.testing.assert_array_equal(decode(page, book), patterns)

    def test_zero_escape_budget_keeps_full_dictionary(self):
        patterns = np.zeros((320, 8, 8), np.uint8)
        book = np.zeros((256, 8, 8), np.uint8)
        page = land._shared_compress(patterns, np.full(320, 3, np.uint8), book,
                                     np.zeros(320, int), np.zeros(320, int), extra=0)[0]
        self.assertEqual(len(page), 640)
        np.testing.assert_array_equal(decode(page, book), patterns)
