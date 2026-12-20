"""Tests for the pure-Python QR code encoder."""

import pytest

from rayforge_pendant.qr import encode_qr_matrix, encode_qr_svg


def test_encode_qr_matrix_valid_dimensions_and_finders():
    url = "http://macbook.local:8765/"
    matrix = encode_qr_matrix(url)
    size = len(matrix)
    assert size in (21, 25, 29, 33, 37, 41)
    assert all(len(row) == size for row in matrix)
    # Top-left finder pattern outer border should be dark
    for i in range(7):
        assert matrix[0][i] is True
        assert matrix[6][i] is True
        assert matrix[i][0] is True
        assert matrix[i][6] is True
    # Center 3x3 of finder should be dark
    assert matrix[3][3] is True


def test_encode_qr_svg_with_token():
    svg = encode_qr_svg("http://10.0.1.42:8765/?token=my-secret-pin-1234")
    assert svg.startswith("<svg ")
    assert svg.endswith("</svg>")
    assert "<rect " in svg


def test_encode_qr_rejects_oversized_payload():
    with pytest.raises(ValueError):
        encode_qr_matrix("x" * 200)
