# -*- coding: utf-8 -*-




import io
import csv


def _clean_string(s):
    s = s.strip()
    if not isinstance(s, str):
        s = str(s, 'utf-8')
    return s


def clean_row_data(h):
    h2 = {}
    for (k, v) in h.items():
        k = clean_field_name(k)
        if k != 'ignore':
            if isinstance(v, str):
                v = _clean_string(v)

            h2[k] = v

    return h2


def clean_field_name(name):
    return name.lower().strip()


def utf8_file_to_csv_dictreader(f):
    text = f.read() if hasattr(f, 'read') else f
    if isinstance(text, bytes):
        text = text.decode('utf-8-sig')
    dialect = csv.Sniffer().sniff(text[:4096], delimiters=',\t')
    # csv.Sniffer does not automatically detect when a file uses the
    # CSV standard "" to escape a double quote. Excel and LibreOffice
    # use this escape by default when saving as CSV.
    dialect.doublequote = True
    return csv.DictReader(io.StringIO(text, newline=''),
                          dialect=dialect)

