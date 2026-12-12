"""X9 price-cap paper rule: live record of bets X9 would skip vs keep.
usage: python3 work/x9_report.py <recalculated tracker.xlsx> [start_serial=46368 (12/12)]
X9 flags a spread/total bet at -111 or worse, or a spread at plus money."""
import sys, datetime, openpyxl, collections
ws = openpyxl.load_workbook(sys.argv[1], data_only=True).worksheets[1]
START = int(sys.argv[2]) if len(sys.argv) > 2 else 46368
ser = lambda A: (A - datetime.datetime(1899, 12, 30)).days if isinstance(A, datetime.datetime) else A
R = collections.defaultdict(lambda: [0, 0, 0.0, 0.0])
for r in range(2, ws.max_row + 1):
    A = ser(ws[f'A{r}'].value); res = ws[f'AS{r}'].value; u = ws[f'AM{r}'].value; pl = ws[f'AT{r}'].value
    o = ws[f'AL{r}'].value; mk = ws[f'AJ{r}'].value
    if not isinstance(A, (int, float)) or A < START or res not in ('W', 'L') or not u or not isinstance(o, (int, float)): continue
    flag = mk in ('Spread', 'Total') and (o <= -111 or (mk == 'Spread' and o >= 100))
    for k in ('X9 would skip' if flag else 'X9 keeps', 'all'):
        d = R[k]; d[0 if res == 'W' else 1] += 1; d[2] += u; d[3] += pl
for k, (w, l, u, p) in R.items():
    print(f"{k:14} {w}-{l}  risk {u:.2f}u  P/L {p:+.2f}u  ROI {p/u*100:+.0f}%")
