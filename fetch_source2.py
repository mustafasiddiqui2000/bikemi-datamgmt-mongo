from pathlib import Path
import pandas as pd
import requests
from bs4 import BeautifulSoup

URL = "https://en.wikipedia.org/wiki/Municipalities_of_Milan"
OUT_PATH = Path("raw") / "source2_milan_zones.csv"


def parse_html_table(table) -> pd.DataFrame:
  rows = []
  headers = []

  thead = table.find("thead")
  if thead:
    headers = [th.get_text(" ", strip=True) for th in thead.find_all("th")]

  for tr in table.find_all("tr"):
    cells = [td.get_text(" ", strip=True) for td in tr.find_all(["th", "td"])]
    if not cells:
      continue
    if not headers and tr.find_all("th") and not tr.find_all("td"):
      headers = cells
      continue
    rows.append(cells)

  if headers:
    max_len = max([len(headers)] + [len(r) for r in rows])
    headers = headers + [f"col_{i}" for i in range(len(headers), max_len)]
    padded_rows = [r + [""] * (max_len - len(r)) for r in rows]
    return pd.DataFrame(padded_rows, columns=headers)

  max_len = max(len(r) for r in rows)
  padded_rows = [r + [""] * (max_len - len(r)) for r in rows]
  return pd.DataFrame(padded_rows)


def main() -> None:
  OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
  headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}
  response = requests.get(URL, headers=headers, timeout=30)
  response.raise_for_status()

  soup = BeautifulSoup(response.text, "html.parser")
  tables = soup.find_all("table", class_="wikitable")
  if not tables:
    raise RuntimeError("No wikitable found on the page.")

  target_df = None
  for tbl in tables:
    df_candidate = parse_html_table(tbl)
    joined_cols = " ".join(str(c).lower() for c in df_candidate.columns)
    if any(k in joined_cols for k in ["municipio", "zone", "population", "area"]):
      target_df = df_candidate
      break

  if target_df is None:
    target_df = parse_html_table(tables[0])

  target_df.to_csv(OUT_PATH, index=False, encoding="utf-8-sig")
  print(f"Saved {len(target_df)} rows to {OUT_PATH}")
  print("Columns:", list(target_df.columns))
  print(target_df.head(10).to_string(index=False))


if __name__ == "__main__":
  main()