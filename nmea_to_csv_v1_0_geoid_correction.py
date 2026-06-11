import csv
import math
from pathlib import Path

# =====================================================
# KONFIGURACJA
# =====================================================

PROJECT_DIR = Path(__file__).parent

NMEA_FILE = (
    PROJECT_DIR
    / "raw_data"
    / "2026-06-07_07-18-06.txt"
)

GEOID_FILE = (
    PROJECT_DIR
    / "model_geoid_2021_evrf2007nh.csv"
)

RTK_FIXES = {4}

# =====================================================
# AUTOMATYCZNE NAZWY WYJŚCIOWE
# =====================================================

BASE_NAME = NMEA_FILE.stem

OUTPUT_ALL = (
    PROJECT_DIR
    / f"{BASE_NAME}_all.csv"
)

OUTPUT_RTK = (
    PROJECT_DIR
    / f"{BASE_NAME}_rtk.csv"
)

# =====================================================
# NMEA HELPERS
# =====================================================

def nmea_to_decimal(coord, hemisphere):

    if not coord:
        return None

    value = float(coord)

    deg = int(value / 100)
    minutes = value - deg * 100

    dec = deg + minutes / 60.0

    if hemisphere in ("S", "W"):
        dec *= -1

    return dec

def format_utc_time(utc):

    if not utc:
        return ""

    hh = utc[0:2]
    mm = utc[2:4]
    ss = utc[4:]

    return f"{hh}:{mm}:{ss}"

# =====================================================
# GEOID
# =====================================================

def load_geoid_model(path):

    geoid = {}

    with open(path, encoding="utf-8") as f:

        reader = csv.DictReader(
            f,
            delimiter=";"
        )

        for row in reader:

            lat = float(row["Szerokosc"])
            lon = float(row["Dlugosc"])

            geoid[(lat, lon)] = float(
                row["Zeta"]
            )

    return geoid


def nearest_geoid(lat, lon, geoid):

    lat_key = (
        math.floor(lat * 100)
        / 100
    )

    lon_key = (
        math.floor(lon * 100)
        / 100
    )

    return geoid.get(
        (
            lat_key,
            lon_key
        )
    )

# =====================================================
# PARSER NMEA
# =====================================================

def parse_nmea(path, geoid):

    rows = []

    current_date = None

    with open(
        path,
        encoding="utf-8"
    ) as f:

        for line in f:

            line = line.strip()

            # =====================================
            # RMC
            # =====================================

            if (
                line.startswith("$GNRMC")
                or
                line.startswith("$GPRMC")
            ):

                p = line.split(",")

                if len(p) > 9 and p[9]:

                    ddmmyy = p[9]

                    current_date = (
                        f"20{ddmmyy[4:6]}-"
                        f"{ddmmyy[2:4]}-"
                        f"{ddmmyy[0:2]}"
                    )

            # =====================================
            # GGA
            # =====================================

            elif (
                line.startswith("$GNGGA")
                or
                line.startswith("$GPGGA")
            ):

                p = line.split(",")

                if len(p) < 15:
                    continue

                try:

                    utc = p[1]

                    lat = nmea_to_decimal(
                        p[2],
                        p[3]
                    )

                    lon = nmea_to_decimal(
                        p[4],
                        p[5]
                    )

                    fix_quality = (
                        int(p[6])
                        if p[6]
                        else 0
                    )

                    sat = (
                        int(p[7])
                        if p[7]
                        else 0
                    )

                    hdop = (
                        float(p[8])
                        if p[8]
                        else None
                    )

                    altitude = (
                        float(p[9])
                        if p[9]
                        else None
                    )

                    geoid_sep = (
                        float(p[11])
                        if p[11]
                        else None
                    )

                    if (
                        lat is None
                        or lon is None
                        or altitude is None
                        or geoid_sep is None
                    ):
                        continue

                    # h = H + N

                    h_ellipsoid = (
                        altitude
                        + geoid_sep
                    )

                    n_pl = nearest_geoid(
                        lat,
                        lon,
                        geoid
                    )

                    if n_pl is None:
                        continue

                    # EVRF2007

                    evrf2007 = (
                        h_ellipsoid
                        - n_pl
                    )

                    if current_date:

                        timestamp = (
                                current_date
                                + " "
                                + format_utc_time(utc)
                        )

                    else:

                        timestamp = format_utc_time(utc)

                    rows.append({

                        "datetime":
                            timestamp,

                        "lat":
                            round(lat, 8),

                        "lon":
                            round(lon, 8),

                        "fix_quality":
                            fix_quality,

                        "sat":
                            sat,

                        "hdop":
                            hdop,

                        "altitude_gga_m":
                            altitude,

                        "geoid_sep_gga_m":
                            geoid_sep,

                        "h_ellipsoid_m":
                            round(
                                h_ellipsoid,
                                3
                            ),

                        "pl_geoid2021_m":
                            round(
                                n_pl,
                                3
                            ),

                        "evrf2007_m":
                            round(
                                evrf2007,
                                3
                            )

                    })

                except Exception:
                    continue

    return rows

# =====================================================
# CSV EXPORT
# =====================================================

def save_csv(path, rows):

    if not rows:

        print(
            f"WARNING: no rows for {path}"
        )

        return

    with open(
        path,
        "w",
        newline="",
        encoding="utf-8"
    ) as f:

        writer = csv.DictWriter(
            f,
            fieldnames=rows[0].keys()
        )

        writer.writeheader()

        writer.writerows(rows)

# =====================================================
# MAIN
# =====================================================

print()
print("Loading geoid model...")

geoid = load_geoid_model(
    GEOID_FILE
)

print(
    f"Loaded {len(geoid):,} geoid points"
)

print()
print(
    f"Processing: {NMEA_FILE.name}"
)

rows = parse_nmea(
    NMEA_FILE,
    geoid
)

print(
    f"Parsed rows: {len(rows)}"
)

save_csv(
    OUTPUT_ALL,
    rows
)

rtk_rows = [

    r
    for r in rows
    if r["fix_quality"]
    in RTK_FIXES

]

save_csv(
    OUTPUT_RTK,
    rtk_rows
)

print(
    f"RTK rows: {len(rtk_rows)}"
)

print()
print(
    f"Saved: {OUTPUT_ALL.name}"
)

print(
    f"Saved: {OUTPUT_RTK.name}"
)

print()
print("DONE")