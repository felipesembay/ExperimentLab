"""Synthetic upload edge cases and CSV round-trip properties; no network."""

import csv
import io
from datetime import UTC, datetime

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from hypothesis import given
from hypothesis import strategies as st

from experimentlab_api.datasets.conversion import DatasetError, convert, display_cell
from experimentlab_api.datasets.models import ColumnMapping, UploadSettings


def parquet_bytes(table: pa.Table, **options: object) -> bytes:
    output = io.BytesIO()
    pq.write_table(table, output, **options)
    return output.getvalue()


def csv_table(data: bytes, **limits: int) -> pa.Table:
    return convert(io.BytesIO(data), "synthetic.csv", "text/csv", UploadSettings(**limits))[0]


def test_csv_types_bom_quotes_newlines_and_nulls() -> None:
    table = csv_table(
        (
            "\ufeffUser ID,Arm,Value,Flag,Note\r\n"
            '001,A,1.5,true,"quoted, synthetic"\r\n'
            '002,B,,false,"line\nsecond"\r\n'
        ).encode()
    )
    assert table.column_names == ["user_id", "arm", "value", "flag", "note"]
    assert table["user_id"].to_pylist() == ["001", "002"]
    assert table["value"].to_pylist() == [1.5, None]
    assert table["flag"].to_pylist() == [True, False]
    assert table["note"].to_pylist() == ["quoted, synthetic", "line\nsecond"]


@pytest.mark.parametrize(
    "data",
    [
        b"",
        b"a,b\n",
        b"a,b\n1\n",
        b'a,b\n1,"unterminated',
        b"a,A\n1,2\n",
        b"!!!\n1\n",
        b"a\n\xff\n",
        b"a\n\x00\n",
        b"a,b\n1,2,3\n",
        b"a\n\n",
        b"a\x00\n1\n",
    ],
)
def test_invalid_csv(data: bytes) -> None:
    with pytest.raises(DatasetError) as error:
        csv_table(data)
    assert error.value.status == 422
    assert repr(data) not in str(error.value)


@pytest.mark.parametrize(
    ("limits", "data"),
    [
        ({"max_rows": 1}, b"a\n1\n2\n"),
        ({"max_columns": 1}, b"a,b\n1,2\n"),
        ({"max_cells": 1}, b"a,b\n1,2\n"),
        ({"max_cell_bytes": 1}, b"a\nxx\n"),
        ({"max_decoded_bytes": 1024}, b"a\n" + b"x" * 1025 + b"\n"),
    ],
)
def test_csv_limits(limits: dict[str, int], data: bytes) -> None:
    with pytest.raises(DatasetError) as error:
        csv_table(data, **limits)
    assert error.value.status == 413


@pytest.mark.parametrize(
    ("filename", "mime", "data"),
    [
        ("../synthetic.csv", "text/csv", b"a\n1\n"),
        ("synthetic.exe", "text/csv", b"a\n1\n"),
        ("synthetic.csv", "application/json", b"a\n1\n"),
        ("synthetic.parquet", "application/octet-stream", b"not parquet"),
        ("synthetic.csv\\.csv", "text/csv", b"a\n1\n"),
    ],
)
def test_allowlist(filename: str, mime: str, data: bytes) -> None:
    with pytest.raises(DatasetError) as error:
        convert(io.BytesIO(data), filename, mime, UploadSettings())
    assert error.value.status == 415


def test_parquet_flat_types_metadata_and_timestamps() -> None:
    table = pa.table(
        {
            "User ID": [1, 2],
            "Arm": ["A", "B"],
            "Outcome": [True, False],
            "When": [datetime(2026, 1, 1, tzinfo=UTC)] * 2,
        }
    )
    raw = parquet_bytes(table.replace_schema_metadata({b"synthetic_untrusted": b"ignored"}))
    result, rename = convert(
        io.BytesIO(raw), "synthetic.parquet", "application/octet-stream", UploadSettings()
    )
    assert result.to_pylist()[0]["when"] == table.to_pylist()[0]["When"]
    assert result.schema.metadata is None
    assert rename["User ID"] == "user_id"
    assert result["outcome"].to_pylist() == [True, False]


@pytest.mark.parametrize(
    "table",
    [
        pa.table({"nested": [[1], [2]]}),
        pa.table({"binary": [b"a"]}),
        pa.table({"empty": pa.array([], type=pa.int64())}),
    ],
)
def test_unsupported_parquet(table: pa.Table) -> None:
    with pytest.raises(DatasetError) as error:
        convert(
            io.BytesIO(parquet_bytes(table)),
            "synthetic.parquet",
            "application/octet-stream",
            UploadSettings(),
        )
    assert error.value.status == 422


@pytest.mark.parametrize(
    "limits",
    [
        {"max_rows": 1},
        {"max_columns": 1},
        {"max_cells": 1},
        {"max_cell_bytes": 1},
        {"max_decoded_bytes": 1024},
    ],
)
def test_parquet_limits_and_dictionary_expansion(limits: dict[str, int]) -> None:
    raw = parquet_bytes(pa.table({"a": ["x" * 2048] * 2, "b": [1, 2]}))
    with pytest.raises(DatasetError) as error:
        convert(
            io.BytesIO(raw),
            "synthetic.parquet",
            "application/octet-stream",
            UploadSettings(**limits),
        )
    assert error.value.status == 413


@pytest.mark.parametrize(
    "value",
    [
        "=1+2",
        "+cmd",
        "-formula",
        "@SUM(A1)",
        "\ttext",
        "\rtext",
        "\ntext",
        "   =cmd",
        "＝cmd",
        '="quoted,cell"',
    ],
)
def test_formula_display_escaping(value: str) -> None:
    assert display_cell(value) == "'" + value
    assert display_cell(-3) == -3


@given(
    st.lists(
        st.text(
            alphabet=st.characters(blacklist_categories=("Cs",), blacklist_characters="\x00"),
            min_size=1,
            max_size=30,
        ),
        min_size=1,
        max_size=20,
    )
)
def test_csv_text_roundtrip(values: list[str]) -> None:
    # Prefix forces a string column while still fuzzing CSV quoting/Unicode/newlines.
    text = io.StringIO(newline="")
    writer = csv.writer(text)
    writer.writerow(["synthetic_text"])
    for value in values:
        writer.writerow(["synthetic:" + value])
    assert csv_table(text.getvalue().encode())["synthetic_text"].to_pylist() == [
        "synthetic:" + v for v in values
    ]


def test_mapping_roles_are_explicit() -> None:
    mapping = ColumnMapping(
        user_id="id",
        treatment="arm",
        outcomes=("outcome",),
        treatment_labels={"A": "control", "B": "treatment"},
    )
    assert mapping.columns() == {"id", "arm", "outcome"}
    assert mapping.covariates == ()


@given(st.binary(max_size=1000))
def test_csv_binary_fuzz_fails_with_domain_error_or_valid_table(data: bytes) -> None:
    try:
        table = csv_table(data)
    except DatasetError as error:
        status = error.status
    else:
        status = None
        table.validate(full=True)
        assert table.num_rows > 0
    assert status is None or status in {413, 422}


@given(st.binary(max_size=500))
def test_corrupt_parquet_fuzz(data: bytes) -> None:
    try:
        table, _ = convert(
            io.BytesIO(b"PAR1" + data),
            "synthetic.parquet",
            "application/octet-stream",
            UploadSettings(),
        )
    except DatasetError as error:
        status = error.status
    else:
        status = None
        table.validate(full=True)
    assert status is None or status in {413, 422}


@pytest.mark.parametrize(
    "data", [b"a\n9223372036854775808\n", b"a\n0001\n", b"a\nNA\n", b"a\n9007199254740993\n1.0\n"]
)
def test_csv_ambiguous_identifiers_are_not_rounded(data: bytes) -> None:
    table = csv_table(data)
    assert pa.types.is_string(table["a"].type)


def test_file_byte_limit_and_compressed_expansion() -> None:
    with pytest.raises(DatasetError) as error:
        csv_table(b"a\n" + b"x" * (1024 * 1024), max_mb=1)
    assert error.value.status == 413
    raw = parquet_bytes(pa.table({"a": ["synthetic" * 128] * 2000}), compression="zstd")
    assert len(raw) < 10000
    with pytest.raises(DatasetError) as error:
        convert(
            io.BytesIO(raw),
            "synthetic.parquet",
            "application/octet-stream",
            UploadSettings(max_decoded_bytes=1024 * 1024),
        )
    assert error.value.status == 413


def test_preview_large_integers_and_nonfinite_are_display_only() -> None:
    assert display_cell(2**53) == str(2**53)
    assert display_cell(-(2**53)) == str(-(2**53))
    assert display_cell(2**53 - 1) == 2**53 - 1
    assert display_cell(True) is True
    assert display_cell(float("inf")) is None
