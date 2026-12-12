from pathlib import Path
import pandas as pd


def _clean_numeric_series(series: pd.Series) -> pd.Series:
  cleaned = (
      series.astype(str)
      .str.replace(r"\[.*?\]", "", regex=True)
      .str.replace(",", "", regex=False)
      .str.replace(" ", "", regex=False)
      .str.strip()
  )
  return pd.to_numeric(cleaned, errors="coerce")


def load_and_transform_source1(source1_path: Path) -> pd.DataFrame:
  df = pd.read_csv(source1_path)
  df.columns = [c.strip() for c in df.columns]

  if "zd_attuale" not in df.columns:
    raise KeyError(
        f"'zd_attuale' column not found in Source 1. Found: {list(df.columns)}"
    )

  df["zd_attuale"] = pd.to_numeric(df["zd_attuale"], errors="coerce")
  df = df.dropna(subset=["zd_attuale"]).copy()
  df["zd_attuale"] = df["zd_attuale"].astype(int)
  df = df[df["zd_attuale"].between(1, 9)].copy()

  if "stalli" in df.columns:
    df["stalli_num"] = _clean_numeric_series(df["stalli"]).fillna(0)
  else:
    df["stalli_num"] = 0.0

  grouped = (
      df.groupby("zd_attuale", as_index=False)
      .agg(
          stations_count=("zd_attuale", "count"),
          total_stalli=("stalli_num", "sum"),
          avg_stalli_per_station=("stalli_num", "mean"),
      )
      .sort_values("zd_attuale")
      .reset_index(drop=True)
  )
  grouped["avg_stalli_per_station"] = grouped["avg_stalli_per_station"].round(2)
  return grouped


def load_and_transform_source2(source2_path: Path) -> pd.DataFrame:
  df = pd.read_csv(source2_path)
  df.columns = [c.strip() for c in df.columns]

  df["zd_attuale"] = _clean_numeric_series(df["Municipality"])
  df = df.dropna(subset=["zd_attuale"]).copy()
  df["zd_attuale"] = df["zd_attuale"].astype(int)
  df = df[df["zd_attuale"].between(1, 9)].copy()

  area_col = next((c for c in df.columns if c.lower().startswith("area")), None)
  pop_col = next(
      (c for c in df.columns if c.lower().startswith("population (")), None
  )
  dens_col = next(
      (c for c in df.columns if "density" in c.lower()), None
  )
  quart_col = next(
      (c for c in df.columns if "quartieri" in c.lower()), None
  )

  out = pd.DataFrame({
      "zd_attuale": df["zd_attuale"],
      "municipio_name": df["Name"].astype(str).str.strip(),
      "area_km2": (
          _clean_numeric_series(df[area_col]) if area_col else pd.NA
      ),
      "population_2024": (
          _clean_numeric_series(df[pop_col]) if pop_col else pd.NA
      ),
      "pop_density_per_km2": (
          _clean_numeric_series(df[dens_col]) if dens_col else pd.NA
      ),
      "quartieri": (
          df[quart_col].astype(str).str.strip() if quart_col else ""
      ),
  })
  return out.sort_values("zd_attuale").reset_index(drop=True)


def build_enriched_zones(
    zones_summary: pd.DataFrame, zones_info: pd.DataFrame
) -> pd.DataFrame:
  merged = pd.merge(zones_info, zones_summary, on="zd_attuale", how="left")
  merged["stations_count"] = merged["stations_count"].fillna(0).astype(int)
  merged["total_stalli"] = merged["total_stalli"].fillna(0.0)
  merged["avg_stalli_per_station"] = merged["avg_stalli_per_station"].fillna(
      0.0
  )

  pop = pd.to_numeric(merged["population_2024"], errors="coerce")
  area = pd.to_numeric(merged["area_km2"], errors="coerce")

  merged["stalli_per_10k_pop"] = (
      (merged["total_stalli"] / pop) * 10000
  ).round(2)
  merged["stations_per_km2"] = (merged["stations_count"] / area).round(2)
  merged["stalli_per_km2"] = (merged["total_stalli"] / area).round(2)
  return merged.sort_values("zd_attuale").reset_index(drop=True)