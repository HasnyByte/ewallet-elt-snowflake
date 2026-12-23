from scripts.verify_landing import compare

V1 = (1, "10:00")
V1_UPDATED = (1, "11:00")
V2 = (2, "10:00")


def test_identical_data_passes():
    assert compare(source=[V1, V2], landed=[V2, V1]) == (0, 0)


def test_missing_row_is_reported():
    assert compare(source=[V1, V2], landed=[V1]) == (1, 0)


def test_same_version_twice_is_a_duplicate():
    assert compare(source=[V1], landed=[V1, V1]) == (0, 1)


def test_older_version_of_an_updated_row_is_not_an_error():
    assert compare(source=[V1_UPDATED], landed=[V1, V1_UPDATED]) == (0, 0)
