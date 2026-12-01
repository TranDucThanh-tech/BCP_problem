#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
analyze_bcp.py - Gộp toàn bộ file kết quả BCP (Bandwidth Coloring Problem),
xuất rất nhiều bảng (Excel / CSV / ảnh PNG) và đồ thị so sánh các encoder/solver.

Cách dùng (chạy từ thư mục gốc BCP_problem, hoặc từ src nếu experiments nằm trong src):
    python3 -m experiments.plot
    python3 -m experiments.plot --ref "ladder_2 [incremental]" --baseline "order_2 [plain]"
    python3 -m experiments.plot --dir <thư mục csv> --out <thư mục lưu>

Chọn nhóm cần thống kê (mặc định chỉ nhóm SAT: cnf-* của bạn + bcpcpp):
    python3 -m experiments.plot --list                          # liệt kê các cấu hình tìm thấy + cái nào được chọn
    python3 -m experiments.plot --type sat                      # chỉ SAT (mặc định)
    python3 -m experiments.plot --type sat,cp                   # SAT + CP-SAT
    python3 -m experiments.plot --type all                      # tất cả mọi loại solver
    python3 -m experiments.plot --impl python                   # chỉ bản Python của bạn (python | cpp | all)
    python3 -m experiments.plot --mode incremental              # chỉ incremental (plain | incremental | all)
    python3 -m experiments.plot --encoders ladder,order_2       # chỉ các encoder này (khớp chuỗi con; "=order" để khớp chính xác)
    python3 -m experiments.plot --exclude "staircase"           # bỏ nhãn khớp regex
    python3 -m experiments.plot --tag python_inc --impl python --mode incremental   # lưu vào plots/python_inc
Các bộ lọc kết hợp được với nhau.

Mặc định: đọc  <BCP_problem>/result  và lưu vào  <BCP_problem>/plots
(<BCP_problem> được tự tìm: thư mục cha có cả src/ và result/, hoặc cha của src/).

Yêu cầu: pip install pandas numpy matplotlib openpyxl

Quy ước tên file (tự nhận diện):
    bcp_cnf-<plain|incremental>_encoder-<tên encoder>_t3600s_<timestamp>.csv   -> Python (của bạn)
    bcp_bcpcpp_<method>_<flags>_t3600s_<timestamp>.csv                         -> C++ (bài báo khác)
        1G = order, 2G = order_2 (sửa trong ENC_MAP nếu cần)
Nếu một cấu hình có nhiều file (nhiều timestamp) thì chỉ lấy file mới nhất
(thêm --all-versions để giữ tất cả, nhãn sẽ kèm timestamp).
"""
import argparse
import re
import sys
import warnings
from numbers import Integral, Real
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import Normalize

warnings.filterwarnings("ignore")
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3})

ENC_MAP = {"1G": "order", "2G": "order_2"}          # ánh xạ method C++ -> tên encoder
ALIASES = {}                                         # đổi tên nhãn tùy ý: {"nhãn cũ": "nhãn mới"}
FN_RE = re.compile(r"^bcp_(?P<body>.+?)_t(?P<tl>\d+)s_(?P<ts>\d{8}-\d{4}(?:\d{2})?)$")

# ----------------------------------------------------------------------------
# Tiện ích
# ----------------------------------------------------------------------------
def sgm(x, shift=1.0):
    """Shifted geometric mean."""
    x = np.asarray(x, dtype=float)
    x = x[~np.isnan(x)]
    if len(x) == 0:
        return np.nan
    return float(np.exp(np.mean(np.log(np.maximum(x, 0) + shift))) - shift)


def fmt(v):
    if v is None:
        return ""
    if isinstance(v, (bool, np.bool_)):
        return str(v)
    if isinstance(v, Integral):
        return f"{int(v):,}"
    if isinstance(v, Real):
        if np.isnan(v):
            return ""
        if np.isinf(v):
            return "inf"
        a = abs(v)
        if a >= 1000:
            return f"{v:,.0f}"
        if a >= 100:
            return f"{v:.1f}"
        if a >= 1:
            return f"{v:.2f}"
        if a == 0:
            return "0"
        return f"{v:.4f}"
    s = str(v)
    return s if s != "nan" else ""


def family_of(name):
    n = str(name)
    m = re.match(r"^GEOM\d+([ab]?)\.col$", n)
    if m:
        return "GEOM" + m.group(1)
    if re.match(r"^c\d+", n):
        return "c"
    return "other"


SAT_PREFIXES = ("cnf-", "bcpcpp_")      # các tiền tố tên file thuộc nhóm giải bằng SAT
CP_HINTS = ("cpsat", "cp-sat", "cp_sat", "cp-", "cp_", "ortools")


def solver_type(body):
    """sat | cp | other"""
    b = body.lower()
    if b.startswith(SAT_PREFIXES):
        return "sat"
    if any(h in b for h in CP_HINTS):
        return "cp"
    return "other"


def parse_label(body):
    """Trả về (label, impl, encoder, mode)."""
    if body.startswith("cnf-"):
        m = re.match(r"cnf-(?P<mode>[^_]+)_encoder-(?P<enc>.+)$", body)
        if m:
            return f"{m['enc']} [{m['mode']}]", "Python", m["enc"], m["mode"]
    if body.startswith("bcpcpp_"):
        s = body[len("bcpcpp_"):]
        s = s.replace("use-symmetry-breaking", "sym").replace("use-pairwise", "pw")
        s = re.sub(r"[_\-]+", "-", s).strip("-")
        tok = s.split("-")[0]
        mode = "incremental" if re.search(r"(^|-)i(-|$)", s) else "plain"
        return f"C++ {s}", "C++", ENC_MAP.get(tok, tok), mode
    return body, "other", body, "plain"



FAILED = []


class section:
    """Khối an toàn: nếu lỗi (thiếu cột/dữ liệu...) thì in cảnh báo rồi bỏ qua, không làm dừng cả script."""
    def __init__(self, name):
        self.name = name

    def __enter__(self):
        return self

    def __exit__(self, et, ev, tb):
        if et is None:
            return False
        if issubclass(et, (KeyboardInterrupt, SystemExit)):
            return False
        line = tb.tb_lineno if tb else "?"
        t = tb
        while t is not None and t.tb_next is not None:
            t = t.tb_next
        line = t.tb_lineno if t else line
        print(f"[!] Bỏ qua phần '{self.name}' (thiếu dữ liệu?): {et.__name__}: {ev}  [dòng {line}]")
        FAILED.append(self.name)
        plt.close("all")
        return True

# ----------------------------------------------------------------------------
# Đọc dữ liệu
# ----------------------------------------------------------------------------
def _csv_list(txt):
    return [t.strip().lower() for t in str(txt).split(",") if t.strip()] if txt else []


def load_all(folder, keep_all=False, include=None, exclude=None, types=("sat",), impls=("all",),
             modes=("all",), encoders=(), list_only=False):
    files = sorted(Path(folder).expanduser().glob("bcp_*.csv"))
    if not files:
        sys.exit(f"Không tìm thấy file bcp_*.csv trong {folder}")
    chosen, report = {}, []
    for f in files:
        m = FN_RE.match(f.stem)
        if m:
            body, tl, ts = m["body"], int(m["tl"]), m["ts"]
        else:
            body, tl, ts = f.stem, 3600, "0"
        label, impl, enc, mode = parse_label(body)
        stype = solver_type(body)
        if keep_all:
            label = f"{label} @{ts}"
        label = ALIASES.get(label, label)
        impl_key = {"Python": "python", "C++": "cpp"}.get(impl, impl.lower())
        why = None
        if "all" not in types and stype not in types:
            why = f"type={stype}"
        elif "all" not in impls and impl_key not in impls:
            why = f"impl={impl_key}"
        elif "all" not in modes and mode not in modes:
            why = f"mode={mode}"
        elif encoders and not any((e[1:] == enc.lower()) if e.startswith("=") else (e in label.lower() or e in enc.lower())
                                  for e in encoders):
            why = "encoder không khớp"
        elif include and not re.search(include, label):
            why = "không khớp --include"
        elif exclude and re.search(exclude, label):
            why = "khớp --exclude"
        report.append(dict(file=f.name, label=label, type=stype, impl=impl_key, mode=mode, encoder=enc,
                           selected="CÓ" if why is None else f"không ({why})"))
        if why is not None:
            continue
        key = label
        if key not in chosen or ts > chosen[key]["ts"]:
            chosen[key] = dict(path=f, ts=ts, tl=tl, impl=impl, enc=enc, mode=mode, stype=stype)
    if list_only:
        with pd.option_context("display.width", 250, "display.max_colwidth", 70, "display.max_rows", 500):
            print(pd.DataFrame(report).to_string(index=False))
        sys.exit(0)
    n_skip = sum(1 for r in report if r["selected"] != "CÓ")
    if n_skip:
        print(f"  (bộ lọc loại {n_skip}/{len(report)} file; dùng --list để xem chi tiết)")
    frames, tls = [], []
    WALL_CANDS = ["wall", "wall_time", "time_used", "time", "cpu", "runtime"]
    for label, info in chosen.items():
        try:
            d = pd.read_csv(info["path"])
        except Exception as e:  # file lỗi/rỗng
            print(f"[!] Bỏ qua {info['path'].name}: {e}")
            continue
        d.columns = [str(c).strip().lower() for c in d.columns]
        if "instance" not in d.columns:
            print(f"[!] Bỏ qua {info['path'].name}: thiếu cột instance")
            continue
        d = d[d["instance"].notna()].copy()
        if d.empty:
            print(f"[!] Bỏ qua {info['path'].name}: không có dòng dữ liệu")
            continue
        out = pd.DataFrame({"instance": d["instance"].astype(str).str.strip()})
        out["label"], out["impl"], out["enc"], out["mode"] = label, info["impl"], info["enc"], info["mode"]
        out["file"] = info["path"].name
        out["stype"] = info["stype"]
        # cột số: thiếu cột hoặc ô trống/chữ -> NaN (coi như không có)
        for c in ["v", "e", "span", "vars", "clauses", "conflicts",
                  "encoding_time", "solving_time", "lb", "ub"]:
            out[c] = pd.to_numeric(d[c], errors="coerce") if c in d.columns else np.nan
        # File C++: chỉ dùng cột "variables" (số biến thật sự trong mệnh đề). Cột "vars" của C++ là số cộng dồn nên bỏ qua;
        # nếu file C++ thiếu "variables" thì số biến coi như không có (không dùng "vars" thay thế).
        if info["impl"] == "C++":
            out["vars"] = pd.to_numeric(d["variables"], errors="coerce") if "variables" in d.columns else np.nan
        # cột thời gian: lấy cột đầu tiên trong danh sách ứng viên có dữ liệu
        out["wall"] = np.nan
        for wc in WALL_CANDS:
            if wc in d.columns:
                tmp = pd.to_numeric(d[wc], errors="coerce")
                if tmp.notna().any():
                    out["wall"] = tmp
                    break
        out = out.rename(columns={"v": "V", "e": "E"})
        if "status" in d.columns:
            st = d["status"].astype(str).str.strip().str.lower()
            st = st.where(d["status"].notna(), "")
        else:
            st = pd.Series("", index=d.index)
            print(f"[!] {info['path'].name}: thiếu cột status -> suy luận từ thời gian")
        out["status"] = st.values
        out["TL"] = info["tl"]
        # status trống: suy luận (có thời gian < TL => đã giải; có thời gian >= TL => timeout; không có gì => bỏ dòng)
        empty = out["status"].eq("")
        out.loc[empty & out["wall"].notna() & (out["wall"] < info["tl"] * 0.999), "status"] = "optimal"
        out.loc[empty & out["wall"].notna() & (out["wall"] >= info["tl"] * 0.999), "status"] = "timeout"
        out = out[~(out["status"].eq(""))]
        solved_ = out["status"].isin(["optimal", "opt", "solved"])
        out = out[~(solved_ & out["wall"].isna())]   # báo đã giải nhưng không có thời gian -> coi như không có dữ liệu
        if out.empty:
            print(f"[!] Bỏ qua {info['path'].name}: không còn dòng hợp lệ")
            continue
        tls.append(info["tl"])
        frames.append(out)
        print(f"  + {label:45s} {len(out):4d} dòng  <- {info['path'].name}")
    if not frames:
        sys.exit("Không có file nào hợp lệ.")
    df = pd.concat(frames, ignore_index=True)
    TL = max(tls) if tls else 3600
    # điền V, E còn thiếu từ cấu hình khác hoặc từ tên instance
    for c in ["V", "E"]:
        df[c] = df[c].fillna(df.groupby("instance")[c].transform("first"))

    def _v_from_name(n):
        m = re.match(r"^GEOM(\d+)", n) or re.match(r"^c(\d+)_", n)
        return float(m.group(1)) if m else np.nan
    df["V"] = df["V"].fillna(df["instance"].map(_v_from_name))
    df["solved"] = df["status"].isin(["optimal", "opt", "solved"])
    df["wall_eff"] = np.where(df["solved"], df["wall"], TL).astype(float)
    df["wall_eff"] = df["wall_eff"].clip(upper=TL).fillna(TL)
    df["par2"] = np.where(df["solved"], df["wall_eff"], 2 * TL)
    df["family"] = df["instance"].map(family_of)
    return df, TL


# ----------------------------------------------------------------------------
# Lưu bảng
# ----------------------------------------------------------------------------
class Out:
    def __init__(self, root):
        self.root = Path(root)
        self.tdir = self.root / "tables_png"
        self.cdir = self.root / "csv"
        self.gdir = self.root / "charts"
        for d in (self.tdir, self.cdir, self.gdir):
            d.mkdir(parents=True, exist_ok=True)
        self.tables = {}   # name -> dict

    def add(self, name, title, df, better=None, hl=None, mask=None, png=True):
        if df is None or len(df) == 0:
            df = pd.DataFrame({"kết quả": ["(không có dữ liệu)"]})
            better, hl, mask = None, None, None
        self.tables[name] = dict(title=title, df=df, hl=hl)
        df.to_csv(self.cdir / f"{name}.csv", encoding="utf-8-sig")
        if png:
            try:
                table_png(df, self.tdir / f"{name}.png", title, better, hl, mask)
            except Exception as e:
                print(f"[!] Không vẽ được bảng PNG {name}: {e}")

    def fig(self, fig, name):
        fig.savefig(self.gdir / f"{name}.png", dpi=150, bbox_inches="tight")
        plt.close(fig)

    def excel(self, path):
        from openpyxl.formatting.rule import ColorScaleRule
        from openpyxl.styles import Font, PatternFill, Alignment
        from openpyxl.utils import get_column_letter
        used = set()
        rows = []
        with pd.ExcelWriter(path, engine="openpyxl") as xw:
            for name, t in self.tables.items():
                sh = re.sub(r"[\[\]\*\?/\\:]", "_", name)[:31]
                while sh in used:
                    sh = sh[:28] + "_x"
                used.add(sh)
                rows.append((sh, t["title"]))
                df = t["df"]
                keep_idx = not isinstance(df.index, pd.RangeIndex)
                try:
                    df.to_excel(xw, sheet_name=sh, index=keep_idx)
                except Exception as e:
                    print(f"[!] Không ghi được sheet {sh}: {e}")
                    continue
                try:   # định dạng chỉ là phần phụ, lỗi thì bỏ qua
                    ws = xw.sheets[sh]
                    off = 2 if keep_idx else 1
                    for c in range(1, ws.max_column + 1):
                        cell = ws.cell(row=1, column=c)
                        cell.font = Font(bold=True, color="FFFFFF")
                        cell.fill = PatternFill("solid", fgColor="2F4B7C")
                        cell.alignment = Alignment(wrap_text=True, vertical="center")
                        w = max(len(str(ws.cell(row=r, column=c).value or "")) for r in range(1, min(ws.max_row, 60) + 1))
                        ws.column_dimensions[get_column_letter(c)].width = min(max(10, w + 2), 48)
                    ws.freeze_panes = ws.cell(row=2, column=off)
                    if t["hl"]:
                        cols, how = t["hl"]
                        pos = [list(df.columns).index(c) + off for c in cols if c in df.columns]
                        if pos:
                            c0, c1 = min(pos), max(pos)
                            good, bad = ("63BE7B", "F8696B") if how == "min" else ("F8696B", "63BE7B")
                            for r in range(2, len(df) + 2):
                                rng = f"{get_column_letter(c0)}{r}:{get_column_letter(c1)}{r}"
                                ws.conditional_formatting.add(
                                    rng, ColorScaleRule(start_type="min", start_color=good,
                                                        mid_type="percentile", mid_value=50, mid_color="FFEB84",
                                                        end_type="max", end_color=bad))
                except Exception as e:
                    print(f"[!] Không định dạng được sheet {sh}: {e}")
            pd.DataFrame(rows, columns=["sheet", "mô tả"]).to_excel(xw, sheet_name="INDEX", index=False)
            try:
                wb = xw.book
                wb.move_sheet("INDEX", offset=-len(wb.sheetnames) + 1)
            except Exception:
                pass


def table_png(df, path, title, better=None, row_hl=None, mask=None, max_rows=75):
    df = df.head(max_rows)
    keep_idx = not isinstance(df.index, pd.RangeIndex)
    off = 1 if keep_idx else 0
    cols = [str(c) for c in df.columns]
    headers = ([str(df.index.name or "")] if keep_idx else []) + cols
    vals = df.to_numpy(dtype=object)
    text = []
    for ri in range(len(df)):
        row = [str(df.index[ri])] if keep_idx else []
        row += [fmt(v) for v in vals[ri]]
        text.append(row)
    nr, nc = len(text), len(headers)
    colors = [["white" if r % 2 == 0 else "#f3f5f8" for _ in range(nc)] for r in range(nr)]
    num = df.apply(pd.to_numeric, errors="coerce")
    num.columns = cols
    if better:
        for col, how in better.items():
            if col in num.columns and num[col].notna().any():
                s = num[col]
                tgt = s.min() if how == "min" else s.max()
                for r in range(nr):
                    if s.iloc[r] == tgt:
                        colors[r][cols.index(col) + off] = "#c6efce"
    if row_hl:
        hcols, how = row_hl
        hcols = [str(c) for c in hcols if str(c) in num.columns]
        for r in range(nr):
            row = num[hcols].iloc[r]
            if row.notna().any():
                tgt = row.min() if how == "min" else row.max()
                for c in hcols:
                    if row[c] == tgt:
                        colors[r][cols.index(c) + off] = "#c6efce"
    if mask is not None:
        m = mask.reindex(index=df.index, columns=df.columns).fillna(False).to_numpy(dtype=bool)
        for r in range(nr):
            for c in range(m.shape[1]):
                if m[r, c]:
                    colors[r][c + off] = "#f8cbad"
    heads = [h.replace(" [", "\n[").replace("_vs_", "\nvs\n") for h in headers]
    widths = []
    for ci in range(nc):
        wh = max(len(x) for x in heads[ci].split("\n"))
        wc = max([len(t[ci]) for t in text] + [1])
        widths.append(max(wh, wc, 4))
    fw = min(max(6, sum(widths) * 0.085 + 0.6), 45)
    fh = 0.27 * (nr + 2) + 1.3
    fig, ax = plt.subplots(figsize=(fw, fh))
    ax.axis("off")
    ax.set_title(title, fontsize=11, fontweight="bold", loc="left")
    tbl = ax.table(cellText=text, colLabels=heads, cellLoc="center", loc="upper center",
                   cellColours=colors, colWidths=[w / sum(widths) for w in widths])
    tbl.auto_set_font_size(False)
    tbl.set_fontsize(8)
    tbl.scale(1, 1.35)
    for c in range(nc):
        cell = tbl[0, c]
        cell.set_facecolor("#2f4b7c")
        cell.set_text_props(color="white", fontweight="bold")
        cell.set_height(cell.get_height() * 1.9)
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)


# ----------------------------------------------------------------------------
# Bảng tổng hợp
# ----------------------------------------------------------------------------
SUM_BETTER = {"solved": "max", "timeouts": "min", "solved_pct": "max", "PAR2_mean": "min",
              "SGM_s": "min", "SGM_solved_s": "min", "mean_s": "min", "median_s": "min",
              "sum_solved_s": "min", "sum_total_s": "min", "sum_par2_s": "min",
              "avg_vars": "min", "avg_clauses": "min"}


def summary_table(d, configs):
    rows = {}
    for lab in configs:
        g = d[d["label"] == lab]
        if g.empty:
            continue
        s = g[g["solved"]]
        rows[lab] = dict(
            n_inst=len(g), solved=int(g["solved"].sum()), timeouts=int((~g["solved"]).sum()),
            solved_pct=100 * g["solved"].mean(), PAR2_mean=g["par2"].mean(),
            SGM_s=sgm(g["wall_eff"]), SGM_solved_s=sgm(s["wall"]),
            mean_s=g["wall_eff"].mean(), median_s=g["wall_eff"].median(),
            max_solved_s=s["wall"].max() if len(s) else np.nan,
            sum_solved_s=s["wall"].sum(),
            sum_total_s=g["wall_eff"].sum(),     # timeout tính = TL
            sum_par2_s=g["par2"].sum(),          # timeout tính = 2*TL
            avg_vars=g["vars"].mean(), avg_clauses=g["clauses"].mean())
    cols = ["n_inst", "solved", "timeouts", "solved_pct", "PAR2_mean", "SGM_s", "SGM_solved_s", "mean_s",
            "median_s", "max_solved_s", "sum_solved_s", "sum_total_s", "sum_par2_s", "avg_vars", "avg_clauses"]
    if not rows:
        t = pd.DataFrame(columns=cols)
        t.index.name = "config"
        return t
    t = pd.DataFrame(rows).T
    for c in ["n_inst", "solved", "timeouts"]:
        t[c] = pd.to_numeric(t[c], errors="coerce").fillna(0).astype(int)
    t = t.sort_values(["solved", "PAR2_mean"], ascending=[False, True])
    t.index.name = "config"
    return t


def pairwise(P, tol=0.10):
    labs = list(P.columns)
    W = pd.DataFrame(0, index=labs, columns=labs, dtype=int)
    R = pd.DataFrame(np.nan, index=labs, columns=labs)
    for a in labs:
        for b in labs:
            if a == b:
                continue
            both = P[a].notna() & P[b].notna()
            if both.sum() == 0:
                continue
            pa, pb = P.loc[both, a], P.loc[both, b]
            W.loc[a, b] = int((pa * (1 + tol) < pb).sum())
            R.loc[a, b] = sgm(pb) / sgm(pa)
    W.index.name = "A faster than B →"
    R.index.name = "SGM(B)/SGM(A)"
    return W, R


def matrix_heatmap(M, title, out, name, ratio=False):
    n = len(M)
    fig, ax = plt.subplots(figsize=(max(6, 0.75 * n + 2), max(5, 0.65 * n + 1.5)))
    A = M.to_numpy(dtype=float)
    if ratio:
        L = np.log2(np.where(A > 0, A, np.nan))
        im = ax.imshow(L, cmap="RdYlGn", vmin=-2, vmax=2)
    else:
        im = ax.imshow(A, cmap="Blues", vmin=0, vmax=max(1, np.nanmax(A)))
    ax.set_xticks(range(n))
    ax.set_yticks(range(n))
    ax.set_xticklabels(M.columns, rotation=60, ha="right", fontsize=7)
    ax.set_yticklabels(M.index, fontsize=7)
    ax.grid(False)
    for i in range(n):
        for j in range(n):
            if i != j and not np.isnan(A[i, j]):
                ax.text(j, i, f"{A[i, j]:.2f}" if ratio else f"{int(A[i, j])}", ha="center", va="center", fontsize=7)
    ax.set_title(title, fontsize=10)
    ax.set_xlabel("B (cột)")
    ax.set_ylabel("A (hàng)")
    fig.colorbar(im, ax=ax, shrink=0.7)
    out.fig(fig, name)


# ----------------------------------------------------------------------------
# main
# ----------------------------------------------------------------------------
def find_root():
    """Tìm thư mục gốc dự án (BCP_problem) để đặt result/ và plots/ cùng mức với src/."""
    here = Path(__file__).resolve()
    for p in here.parents:
        if (p / "src").is_dir() and (p / "result").is_dir():
            return p
        if p.name == "src":
            return p.parent
    return Path.cwd()


def main():
    ROOT = find_root()
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", default=str(ROOT / "result"), help="thư mục chứa bcp_*.csv (mặc định <root>/result)")
    ap.add_argument("--out", default=str(ROOT / "plots"), help="thư mục lưu kết quả (mặc định <root>/plots)")
    ap.add_argument("--ref", default=None, help="cấu hình tham chiếu (chuỗi con của nhãn), mặc định ladder_2 incremental")
    ap.add_argument("--baseline", default=None, help="cấu hình baseline để tính speedup, mặc định order_2 plain")
    ap.add_argument("--min-time", type=float, default=0.1, help="ngưỡng 'không tầm thường' (s) khi đếm thắng/rank")
    ap.add_argument("--hard", type=float, default=1.0, help="instance 'khó' nếu median thời gian >= ngưỡng (s)")
    ap.add_argument("--all-versions", action="store_true")
    ap.add_argument("--type", default="sat", help="nhóm solver: sat (mặc định) | cp | other | all; ghép bằng dấu phẩy, vd sat,cp")
    ap.add_argument("--impl", default="all", help="python | cpp | all (ghép bằng dấu phẩy)")
    ap.add_argument("--mode", default="all", help="plain | incremental | all (ghép bằng dấu phẩy)")
    ap.add_argument("--encoders", default="", help="danh sách encoder, vd ladder,order_2 (khớp chuỗi con; '=order' khớp chính xác)")
    ap.add_argument("--list", action="store_true", help="chỉ liệt kê cấu hình tìm thấy và cái nào được chọn, rồi thoát")
    ap.add_argument("--tag", default="", help="lưu kết quả vào thư mục con <out>/<tag> (để không ghi đè lần chạy khác)")
    ap.add_argument("--include", default=None, help="regex: chỉ giữ nhãn khớp")
    ap.add_argument("--exclude", default=None, help="regex: bỏ nhãn khớp")
    a = ap.parse_args()

    print("Đọc dữ liệu:")
    df, TL = load_all(a.dir, a.all_versions, a.include, a.exclude, _csv_list(a.type) or ["sat"],
                      _csv_list(a.impl) or ["all"], _csv_list(a.mode) or ["all"], _csv_list(a.encoders), a.list)
    if a.tag:
        a.out = str(Path(a.out) / a.tag)
    print(f"Bộ lọc: type={a.type} impl={a.impl} mode={a.mode} encoders={a.encoders or '(tất cả)'} -> lưu vào {a.out}")
    out = Out(a.out)
    configs = sorted(df["label"].unique(),
                     key=lambda l: (df.loc[df.label == l, "impl"].iloc[0],
                                    df.loc[df.label == l, "mode"].iloc[0],
                                    df.loc[df.label == l, "enc"].iloc[0], l))
    n_cfg = len(configs)
    cmap = plt.get_cmap("tab20")
    color = {c: cmap(i % 20) for i, c in enumerate(configs)}
    lstyle = {c: ("--" if df.loc[df.label == c, "mode"].iloc[0] == "incremental" else "-") for c in configs}
    mark = {c: ("o" if df.loc[df.label == c, "impl"].iloc[0] == "Python" else "s") for c in configs}

    # instance meta + thứ tự
    meta = df.drop_duplicates("instance").set_index("instance")[["family", "V", "E"]]
    meta["isg"] = meta["family"].str.startswith("GEOM")
    meta = meta.sort_values(["isg", "V", "family", "E"])
    inst_order = list(meta.index)

    # pivot
    P = df.pivot_table(index="instance", columns="label", values="wall_eff", aggfunc="first").reindex(index=inst_order, columns=configs)
    S = (df.assign(sv=df["solved"].astype(float)).pivot_table(index="instance", columns="label", values="sv",
                                                              aggfunc="max").reindex(index=inst_order, columns=configs).fillna(0) > 0)
    inst_ok = P.notna().all(axis=1)
    common = list(P.index[inst_ok])
    print(f"\n{n_cfg} cấu hình, {len(inst_order)} instance, {len(common)} instance chung cho mọi cấu hình, TL={TL}s")

    best_t = P.where(S).min(axis=1)
    med_t = P.median(axis=1)
    hard_inst = list(P.index[med_t >= a.hard])
    geom_inst = [i for i in inst_order if meta.loc[i, "isg"]]

    # ref / baseline
    summ_all = summary_table(df, configs)

    def resolve(txt, *cands):
        if txt:
            for c in configs:
                if txt.lower() in c.lower():
                    return c
            print(f"[!] Không tìm thấy cấu hình '{txt}'")
        for want in cands:
            for c in configs:
                if all(w in c for w in want):
                    return c
        return None

    ref = resolve(a.ref, ("ladder_2", "incremental")) or summ_all.index[0]
    base = resolve(a.baseline, ("order_2", "plain")) or summ_all.index[-1]
    if base == ref:
        base = [c for c in summ_all.index if c != ref][-1] if n_cfg > 1 else ref
    print(f"ref = {ref} | baseline = {base}")

    # giá trị mặc định để các phần sau vẫn chạy nếu phần trước bị bỏ qua
    impl_of = df.drop_duplicates("label").set_index("label")["impl"].to_dict()
    py_cfg = [c for c in configs if impl_of.get(c) == "Python"]
    cpp_cfg = [c for c in configs if impl_of.get(c) == "C++"]
    pairs, nt_geom = [], []
    ssum, es, et = pd.DataFrame(), pd.DataFrame(), pd.DataFrame()
    Vp = Cp = None


    with section("01 summary_all"):
        out.add("01_summary_all", f"Tổng hợp tất cả instance (TL={TL}s, PAR2 = timeout tính {2*TL}s)", summ_all, SUM_BETTER)
    with section("02 summary_common"):
        d_common = df[df.instance.isin(common)]
        out.add("02_summary_common", f"Tổng hợp trên {len(common)} instance chung cho mọi cấu hình",
                summary_table(d_common, configs), SUM_BETTER)
    with section("03 summary_GEOM"):
        out.add("03_summary_GEOM", "Tổng hợp chỉ họ GEOM", summary_table(df[df.instance.isin(geom_inst)], configs), SUM_BETTER)
    with section("04 summary_hard"):
        out.add("04_summary_hard", f"Tổng hợp instance khó (median thời gian >= {a.hard}s, {len(hard_inst)} instance)",
                summary_table(df[df.instance.isin(hard_inst)], configs), SUM_BETTER)

    with section("05-07 theo họ / kích thước"):
        # ---------------------------------------------------------------- 05-07 theo họ / kích thước
        fam_sgm = df.pivot_table(index="family", columns="label", values="wall_eff", aggfunc=sgm).reindex(columns=configs)
        fam_sgm.index.name = "family"
        out.add("05_by_family_SGM", "SGM thời gian (s) theo họ instance", fam_sgm, hl=(configs, "min"))
        fam_solved = df.pivot_table(index="family", columns="label", values="solved", aggfunc="sum").reindex(columns=configs).fillna(0).astype(int)
        fam_solved.loc["(tổng)"] = fam_solved.sum()
        fam_solved.index.name = "family"
        out.add("06_by_family_solved", "Số instance giải được theo họ", fam_solved, hl=(configs, "max"))
        g = df[df.instance.isin(geom_inst)]
        byV = g.pivot_table(index="V", columns="label", values="wall_eff", aggfunc=sgm).reindex(columns=configs)
        byV.index = byV.index.astype(int)
        byV.index.name = "V"
        out.add("07_by_V_SGM_GEOM", "SGM thời gian (s) của họ GEOM theo số đỉnh V (gộp GEOM, a, b)", byV, hl=(configs, "min"))
        byV_to = g.pivot_table(index="V", columns="label", values="solved", aggfunc=lambda s: int((~s).sum())).reindex(columns=configs)
        byV_to.index = byV_to.index.astype(int)
        byV_to.index.name = "V"
        out.add("07b_timeouts_by_V_GEOM", "Số timeout của họ GEOM theo V", byV_to, hl=(configs, "min"))

    with section("07c-07d theo số cạnh E (GEOM)"):
        ge = meta.loc[geom_inst, "E"].dropna()
        # chia thành tối đa 6 nhóm, số instance mỗi nhóm xấp xỉ nhau
        code = pd.qcut(ge, q=min(6, ge.nunique()), duplicates="drop").cat.codes
        rng = ge.groupby(code).agg(["min", "max", "count"])
        names = {k: f"{int(r['min'])}-{int(r['max'])} (n={int(r['count'])})" for k, r in rng.iterrows()}
        g = df[df.instance.isin(ge.index)].copy()
        g["E_bin"] = g["instance"].map(code)

        byE = g.pivot_table(index="E_bin", columns="label", values="wall_eff", aggfunc=sgm)
        byE = byE.reindex(columns=configs).rename(index=names)
        byE.index.name = "E"
        out.add("07c_by_E_SGM_GEOM", "SGM thời gian (s) của họ GEOM theo nhóm số cạnh E", byE, hl=(configs, "min"))

        byE_to = g.pivot_table(index="E_bin", columns="label", values="solved",
                               aggfunc=lambda s: int((~s).sum()))
        byE_to = byE_to.reindex(columns=configs).rename(index=names)
        byE_to.index.name = "E"
        out.add("07d_timeouts_by_E_GEOM", "Số timeout của họ GEOM theo nhóm số cạnh E", byE_to, hl=(configs, "min"))

    with section("scalability theo E"):
        fams = [f for f in ["GEOM", "GEOMa", "GEOMb"] if f in set(df.family)]
        if fams:
            fig, axs = plt.subplots(1, len(fams), figsize=(7 * len(fams), 6), squeeze=False)
            for ax, f in zip(axs[0], fams):
                for c in configs:
                    d = df[(df.label == c) & (df.family == f)].dropna(subset=["E"]).sort_values("E")
                    ax.plot(d["E"], d["wall_eff"], ls=lstyle[c], marker=mark[c], ms=3, color=color[c], label=c)
                    u = d[~d.solved]
                    ax.scatter(u["E"], u["wall_eff"], marker="x", color="red", s=30, zorder=5)
                ax.set_yscale("log")
                ax.set_xlabel("E (số cạnh)")
                ax.set_ylabel("Thời gian (s)")
                ax.set_title(f"Scalability theo E - {f} (x đỏ = timeout)")
            axs[0][0].legend(fontsize=6, ncol=2)
            out.fig(fig, "scalability_by_E")

    with section("08-09 pivot theo instance"):
        # ---------------------------------------------------------------- 08-09 pivot theo instance
        P_out = meta.loc[inst_order, ["family", "V", "E"]].join(P)
        P_out["best_config"] = P.where(S).dropna(how="all").idxmin(axis=1)
        P_out["best_s"] = best_t
        P_out.index.name = "instance"
        mask_to = pd.DataFrame(False, index=P_out.index, columns=P_out.columns)
        mask_to[configs] = ~S
        out.add("08_time_by_instance", "Thời gian (s) từng instance; ô cam = timeout/không tối ưu, ô xanh = nhanh nhất",
                P_out, hl=(configs, "min"), mask=mask_to)
        rank = P.where(S, np.inf).rank(axis=1, method="min")
        rank_out = meta.loc[inst_order, ["family", "V"]].join(rank)
        rank_out.index.name = "instance"
        out.add("09_rank_by_instance", "Hạng của từng cấu hình trên mỗi instance (1 = tốt nhất, timeout xếp cuối)",
                rank_out, hl=(configs, "min"))

    with section("10 thắng / hạng"):
        # ---------------------------------------------------------------- 10 thắng / hạng
        nontriv = best_t >= a.min_time
        win = (P.le(best_t * 1.05, axis=0)) & S
        strict = (P.le(best_t, axis=0)) & S
        uniq = {c: int((S[c] & ~S.drop(columns=[c]).any(axis=1)).sum()) if n_cfg > 1 else 0 for c in configs}
        rk = rank.where(rank < np.inf)
        w = pd.DataFrame({
            "wins_5%": win.sum(), "wins_5%_nontrivial": win[nontriv].sum(),
            "strict_best": strict.sum(), "strict_best_nontrivial": strict[nontriv].sum(),
            "avg_rank_all": rk.mean(), "avg_rank_nontrivial": rk[nontriv].mean(),
            "solved_unique": pd.Series(uniq),
        }).reindex(configs)
        w = w.sort_values("wins_5%_nontrivial", ascending=False)
        w.index.name = "config"
        out.add("10_wins_and_ranking", f"Số instance nhanh nhất (±5%), hạng trung bình; nontrivial = best >= {a.min_time}s; "
                "solved_unique = chỉ cấu hình này giải được", w,
                {"wins_5%": "max", "wins_5%_nontrivial": "max", "strict_best": "max", "strict_best_nontrivial": "max",
                 "avg_rank_all": "min", "avg_rank_nontrivial": "min", "solved_unique": "max"})

    with section("11-12 đối sánh cặp"):
        # ---------------------------------------------------------------- 11-12 đối sánh cặp
        Wm, Rm = pairwise(P)
        out.add("11_pairwise_wins", "Ma trận: số instance hàng A nhanh hơn cột B hơn 10%", Wm)
        out.add("12_pairwise_SGM_ratio", "Ma trận: SGM(B)/SGM(A) trên instance chung của cặp (>1: A nhanh hơn)", Rm)
        matrix_heatmap(Wm, "Số instance A nhanh hơn B (>10%)", out, "pairwise_wins_matrix")
        matrix_heatmap(Rm, "Tỉ lệ SGM(B)/SGM(A): xanh = hàng A nhanh hơn", out, "pairwise_ratio_matrix", ratio=True)

    with section("13-14 speedup vs baseline"):
        # ---------------------------------------------------------------- 13-14 speedup vs baseline
        nt_geom = [i for i in geom_inst if best_t.get(i, 0) >= a.min_time]
        sp = pd.DataFrame({c: P.loc[nt_geom, base] / P.loc[nt_geom, c] for c in configs})
        sp.index.name = "instance"
        out.add("13_speedup_vs_baseline", f"Speedup = time(baseline: {base}) / time(config), GEOM nontrivial; >1: nhanh hơn baseline",
                sp, hl=(configs, "max"))
        ssum = []
        for c in configs:
            both = P[c].notna() & P[base].notna()
            ssum.append(dict(config=c, SGM_speedup_all=sgm(P.loc[both, base]) / sgm(P.loc[both, c]) if both.any() else np.nan,
                             SGM_speedup_GEOM=sgm(P.loc[[i for i in geom_inst if both[i]], base]) / max(1e-12, sgm(P.loc[[i for i in geom_inst if both[i]], c])) if both.any() else np.nan,
                             SGM_speedup_hard=(sgm(P.loc[[i for i in hard_inst if both[i]], base]) /
                                               max(1e-12, sgm(P.loc[[i for i in hard_inst if both[i]], c]))) if any(both[i] for i in hard_inst) else np.nan,
                             faster_than_base=int((P.loc[both, c] * 1.1 < P.loc[both, base]).sum()),
                             slower_than_base=int((P.loc[both, c] > P.loc[both, base] * 1.1).sum())))
        ssum = pd.DataFrame(ssum).set_index("config").sort_values("SGM_speedup_hard", ascending=False)
        out.add("14_speedup_summary", f"Tóm tắt speedup so với baseline = {base}", ssum,
                {"SGM_speedup_all": "max", "SGM_speedup_GEOM": "max", "SGM_speedup_hard": "max", "faster_than_base": "max"})

    with section("15 plain vs incremental"):
        # ---------------------------------------------------------------- 15 plain vs incremental
        rows = []
        for (impl, enc), gdf in df.groupby(["impl", "enc"]):
            pl = [l for l in gdf[gdf["mode"] == "plain"]["label"].unique()]
            ic = [l for l in gdf[gdf["mode"] == "incremental"]["label"].unique()]
            for lp in pl:
                for li in ic:
                    both = P[lp].notna() & P[li].notna()
                    bh = [i for i in hard_inst if both.get(i, False)]
                    rows.append(dict(impl=impl, encoder=enc, plain=lp, incremental=li,
                                     solved_plain=int(S.loc[both, lp].sum()), solved_inc=int(S.loc[both, li].sum()),
                                     PAR2_plain=np.where(S.loc[both, lp], P.loc[both, lp], 2 * TL).mean(),
                                     PAR2_inc=np.where(S.loc[both, li], P.loc[both, li], 2 * TL).mean(),
                                     SGM_plain=sgm(P.loc[both, lp]), SGM_inc=sgm(P.loc[both, li]),
                                     speedup_SGM=sgm(P.loc[both, lp]) / max(1e-12, sgm(P.loc[both, li])),
                                     speedup_hard=(sgm(P.loc[bh, lp]) / max(1e-12, sgm(P.loc[bh, li]))) if bh else np.nan,
                                     inc_faster=int((P.loc[both, li] * 1.1 < P.loc[both, lp]).sum()),
                                     plain_faster=int((P.loc[both, lp] * 1.1 < P.loc[both, li]).sum())))
        pvi = pd.DataFrame(rows)
        pairs = [(r["plain"], r["incremental"]) for r in rows]
        if len(pvi):
            pvi = pvi.set_index("encoder")
        out.add("15_plain_vs_incremental", "So sánh plain vs incremental cùng encoder (speedup > 1: incremental nhanh hơn)", pvi,
                {"speedup_SGM": "max", "speedup_hard": "max"})

    with section("16 Python vs C++"):
        # ---------------------------------------------------------------- 16 Python vs C++
        cpp_cfg = [c for c in configs if df.loc[df.label == c, "impl"].iloc[0] == "C++"]
        py_cfg = [c for c in configs if df.loc[df.label == c, "impl"].iloc[0] == "Python"]
        if cpp_cfg and py_cfg:
            bestcpp = summ_all.loc[[c for c in summ_all.index if c in cpp_cfg]].index[0]
            rr = []
            for c in configs:
                both = P[c].notna() & P[bestcpp].notna()
                hb = [i for i in hard_inst if both.get(i, False)]
                rr.append(dict(config=c, impl=df.loc[df.label == c, "impl"].iloc[0],
                               SGM_all=sgm(P.loc[both, c]), SGM_hard=sgm(P.loc[hb, c]) if hb else np.nan,
                               ratio_all_vs_bestcpp=sgm(P.loc[both, bestcpp]) / max(1e-12, sgm(P.loc[both, c])),
                               ratio_hard_vs_bestcpp=(sgm(P.loc[hb, bestcpp]) / max(1e-12, sgm(P.loc[hb, c]))) if hb else np.nan))
            out.add("16_python_vs_cpp", f"Mọi cấu hình so với C++ tốt nhất ({bestcpp}); ratio > 1: nhanh hơn C++ tốt nhất",
                    pd.DataFrame(rr).set_index("config"), {"ratio_all_vs_bestcpp": "max", "ratio_hard_vs_bestcpp": "max"})

    with section("17 timeout"):
        # ---------------------------------------------------------------- 17 timeout
        to_rows = []
        for c in configs:
            un = [i for i in inst_order if P.loc[i, c] == P.loc[i, c] and not S.loc[i, c]]
            to_rows.append(dict(config=c, n_unsolved=len(un), instances=", ".join(un)))
        out.add("17_unsolved_list", "Danh sách instance không giải tối ưu của từng cấu hình",
                pd.DataFrame(to_rows).set_index("config"), {"n_unsolved": "min"})
        cnt = (~S & P.notna()).sum(axis=1)
        hardest = pd.DataFrame({"n_configs_unsolved": cnt, "median_s": med_t, "best_s": best_t}).join(meta[["family", "V", "E"]])
        hardest = hardest.sort_values(["n_configs_unsolved", "median_s"], ascending=False).head(25)
        hardest.index.name = "instance"
        out.add("17b_hardest_instances", "25 instance khó nhất (nhiều cấu hình fail nhất / median lớn nhất)", hardest)

    with section("18-19 kích thước encoding"):
        # ---------------------------------------------------------------- 18-19 kích thước encoding
        Vp = df.pivot_table(index="instance", columns="label", values="vars", aggfunc="first").reindex(index=inst_order, columns=configs)
        Cp = df.pivot_table(index="instance", columns="label", values="clauses", aggfunc="first").reindex(index=inst_order, columns=configs)
        Vo, Co = meta.loc[inst_order, ["family", "V", "E"]].join(Vp), meta.loc[inst_order, ["family", "V", "E"]].join(Cp)
        Vo.index.name = Co.index.name = "instance"
        out.add("18_vars_by_instance", "Số biến (vars) theo instance", Vo, hl=(configs, "min"))
        out.add("19_clauses_by_instance", "Số mệnh đề (clauses) theo instance", Co, hl=(configs, "min"))
        sz = pd.DataFrame({
            "geo_mean_vars": [np.exp(np.nanmean(np.log(Vp.loc[geom_inst, c].astype(float)))) for c in configs],
            "geo_mean_clauses": [np.exp(np.nanmean(np.log(Cp.loc[geom_inst, c].astype(float)))) for c in configs],
            "max_clauses": [Cp.loc[geom_inst, c].max() for c in configs],
            "clauses_vs_ref": [np.exp(np.nanmean(np.log(Cp.loc[geom_inst, c].astype(float) / Cp.loc[geom_inst, ref].astype(float))))
                               for c in configs]}, index=configs)
        sz.index.name = "config"
        out.add("20_encoding_size_GEOM", f"Kích thước encoding trên GEOM (clauses_vs_ref: tỉ lệ so với {ref}; <1: gọn hơn)", sz,
                {"geo_mean_vars": "min", "geo_mean_clauses": "min", "max_clauses": "min", "clauses_vs_ref": "min"})

    with section("21 encode vs solve (C++)"):
        # ---------------------------------------------------------------- 21 encode vs solve (C++)
        es = df.dropna(subset=["encoding_time", "solving_time"], how="all")
        if len(es):
            et = es.groupby("label").agg(sum_encoding_s=("encoding_time", "sum"), sum_solving_s=("solving_time", "sum"),
                                         avg_conflicts=("conflicts", "mean"), max_conflicts=("conflicts", "max"))
            et["encoding_share_%"] = 100 * et["sum_encoding_s"] / (et["sum_encoding_s"] + et["sum_solving_s"])
            et.index.name = "config"
            out.add("21_encoding_vs_solving", "Tổng thời gian encode vs solve và conflicts (chỉ file có các cột này, thường là C++)", et)
        cf = df.dropna(subset=["conflicts"])
        if len(cf):
            cp = cf.pivot_table(index="instance", columns="label", values="conflicts", aggfunc="first").reindex(
                [i for i in inst_order if i in set(cf.instance)])
            cp = meta.loc[cp.index, ["family", "V", "E"]].join(cp)
            cp.index.name = "instance"
            out.add("22_conflicts_by_instance", "Số conflicts theo instance (chỉ cấu hình có dữ liệu)", cp, hl=([c for c in cp.columns if c in configs], "min"))

    with section("23 kiểm tra tính đúng"):
        # ---------------------------------------------------------------- 23 kiểm tra tính đúng
        sp_ = df[df.solved].pivot_table(index="instance", columns="label", values="span", aggfunc="first")
        bad = sp_[sp_.nunique(axis=1) > 1]
        if bad.empty:
            chk = pd.DataFrame({"kết quả": ["Không có sai khác bandwidth (span) giữa các cấu hình trên các instance đều giải tối ưu → OK"]})
        else:
            chk = bad.copy()
            chk.index.name = "instance"
        out.add("23_check_span_consistency", "Kiểm tra tính đúng: span (bandwidth tối ưu) phải giống nhau giữa các solver", chk)
        spo = sp_.reindex(inst_order).dropna(how="all")
        spo = meta.loc[spo.index, ["family", "V", "E"]].join(spo)
        spo.index.name = "instance"
        out.add("24_span_by_instance", "Giá trị span (bandwidth) theo instance", spo, png=False)

    with section("25 cactus data"):
        # ---------------------------------------------------------------- 25 cactus data
        cmax = int(S.sum().max())
        cd = pd.DataFrame({c: pd.Series(np.sort(df[(df.label == c) & df.solved]["wall"].to_numpy())) for c in configs})
        cd.index = cd.index + 1
        cd.index.name = "k-th solved"
        out.add("25_cactus_data", "Dữ liệu cactus: thời gian của instance thứ k (đã sắp xếp) mà cấu hình giải được", cd, png=False)

    with section("26 thống kê thời gian theo cấu hình"):
        # ---------------------------------------------------------------- 26 thống kê thời gian theo cấu hình
        q = df.groupby("label")["wall_eff"].describe(percentiles=[.25, .5, .75, .9, .95]).reindex(configs)
        q.index.name = "config"
        out.add("26_time_distribution", "Phân phối thời gian (timeout tính = TL)", q, {"mean": "min", "50%": "min", "75%": "min", "90%": "min"})

    with section("27 tổng thời gian giải"):
        # ---------------------------------------------------------------- 27 tổng thời gian giải
        # 27a: tổng thời gian theo họ (timeout tính = TL)
        fam_sum = df.pivot_table(index="family", columns="label", values="wall_eff", aggfunc="sum").reindex(columns=configs)
        fam_sum.loc["(tổng)"] = fam_sum.sum()
        fam_sum.index.name = "family"
        out.add("27a_total_time_by_family", f"Tổng thời gian (s) theo họ instance (timeout tính = {TL}s)",
                fam_sum, hl=(configs, "min"))

        # 27b: tổng thời gian chỉ tính instance giải được
        fam_sum_s = df[df.solved].pivot_table(index="family", columns="label", values="wall", aggfunc="sum").reindex(columns=configs)
        fam_sum_s.loc["(tổng)"] = fam_sum_s.sum()
        fam_sum_s.index.name = "family"
        out.add("27b_solved_time_by_family", "Tổng thời gian (s) chỉ của các instance giải được, theo họ",
                fam_sum_s, hl=(configs, "min"))

        # 27c: tổng thời gian họ GEOM theo V
        gg = df[df.instance.isin(geom_inst)]
        byV_sum = gg.pivot_table(index="V", columns="label", values="wall_eff", aggfunc="sum").reindex(columns=configs)
        byV_sum.index = byV_sum.index.astype(int)
        byV_sum.index.name = "V"
        out.add("27c_total_time_by_V_GEOM", f"Tổng thời gian (s) họ GEOM theo V (timeout tính = {TL}s)",
                byV_sum, hl=(configs, "min"))

        # 27d: so sánh công bằng - chỉ các instance mà MỌI cấu hình đều giải tối ưu
        all_solved = list(S.index[S.all(axis=1) & P.notna().all(axis=1)])
        if all_solved:
            tt = pd.DataFrame({
                "n_inst_all_solved": len(all_solved),
                "total_s": P.loc[all_solved].sum(),
                "total_h": P.loc[all_solved].sum() / 3600,
                "mean_s": P.loc[all_solved].mean(),
                "max_s": P.loc[all_solved].max(),
            }).reindex(configs)
            tt["vs_best_x"] = tt["total_s"] / tt["total_s"].min()
            tt = tt.sort_values("total_s")
            tt.index.name = "config"
            out.add("27d_total_time_all_solved", f"Tổng thời gian trên {len(all_solved)} instance mà mọi cấu hình đều giải được "
                    "(so sánh công bằng); vs_best_x = gấp bao nhiêu lần cấu hình nhanh nhất",
                    tt, {"total_s": "min", "total_h": "min", "mean_s": "min", "max_s": "min", "vs_best_x": "min"})

    with section("ĐỒ THỊ cactus"):
        # ---------------------------------------------------------------- ĐỒ THỊ cactus
        def cactus(cfgs, title, name, sub=None):
            fig, ax = plt.subplots(figsize=(9, 6))
            for c in cfgs:
                d = df[(df.label == c) & df.solved]
                if sub is not None:
                    d = d[d.instance.isin(sub)]
                t = np.sort(d["wall"].to_numpy())
                if len(t):
                    ax.plot(np.arange(1, len(t) + 1), t, ls=lstyle[c], marker=mark[c], ms=3, lw=1.3, color=color[c], label=c)
            ax.set_yscale("log")
            ax.axhline(TL, color="red", lw=0.8, ls=":")
            ax.set_xlabel("Số instance giải tối ưu")
            ax.set_ylabel("Thời gian (s, log)")
            ax.set_title(title)
            ax.legend(fontsize=7, ncol=2)
            out.fig(fig, name)

        cactus(configs, "Cactus plot - tất cả cấu hình", "cactus_all")
        cactus(configs, "Cactus plot - chỉ họ GEOM", "cactus_GEOM", geom_inst)
        for nm, flt in [("python_plain", lambda c: c in py_cfg and "[plain]" in c),
                        ("python_incremental", lambda c: c in py_cfg and "[incremental]" in c),
                        ("cpp", lambda c: c in cpp_cfg)]:
            cc = [c for c in configs if flt(c)]
            if cc:
                cactus(cc, f"Cactus plot - {nm}", f"cactus_{nm}")
        top = list(summ_all.index[:min(6, n_cfg)])
        cactus(top, "Cactus plot - 6 cấu hình tốt nhất (theo số giải được, PAR2)", "cactus_top6")

    with section("performance profile"):
        # performance profile
        Ps = P.where(S, np.inf)
        ok = np.isfinite(Ps.min(axis=1))
        ratio = Ps[ok].div(Ps[ok].min(axis=1).clip(lower=1e-4), axis=0)
        taus = np.logspace(0, np.log10(max(10, min(1e4, np.nanmax(ratio.replace(np.inf, np.nan).to_numpy())))), 300)
        fig, ax = plt.subplots(figsize=(9, 6))
        for c in configs:
            ax.step(taus, [(ratio[c] <= t).mean() for t in taus], where="post", ls=lstyle[c], color=color[c], label=c)
        ax.set_xscale("log")
        ax.set_xlabel("τ (thời gian ≤ τ × thời gian tốt nhất)")
        ax.set_ylabel("Tỉ lệ instance")
        ax.set_title("Performance profile (Dolan–Moré)")
        ax.legend(fontsize=7, ncol=2)
        out.fig(fig, "performance_profile")

    with section("bar tổng hợp"):
        # bar tổng hợp
        fig, axs = plt.subplots(1, 3, figsize=(17, max(4, 0.35 * n_cfg + 1.5)))
        for ax, col, ttl in zip(axs, ["solved", "PAR2_mean", "SGM_s"], ["Số instance giải được", "PAR2 trung bình (s)", "SGM thời gian (s)"]):
            s = summ_all[col].sort_values(ascending=(col != "solved"))
            ax.barh(s.index, s.values, color=[color[c] for c in s.index])
            ax.set_title(ttl)
            ax.invert_yaxis()
            if col != "solved":
                ax.set_xscale("log")
            for i, v in enumerate(s.values):
                ax.text(v, i, f" {fmt(float(v))}", va="center", fontsize=7)
        out.fig(fig, "bar_summary")

    with section("bar tổng thời gian"):
        # bar tổng thời gian: giải được + phạt timeout
        s = summ_all[["sum_solved_s", "timeouts"]].copy()
        s["timeout_penalty_s"] = s["timeouts"] * TL
        s["total"] = s["sum_solved_s"] + s["timeout_penalty_s"]
        s = s.sort_values("total", ascending=False)
        fig, ax = plt.subplots(figsize=(10, max(4, 0.4 * n_cfg + 1.5)))
        ax.barh(s.index, s["sum_solved_s"], color="#4a7fb5", label="thời gian các instance giải được")
        ax.barh(s.index, s["timeout_penalty_s"], left=s["sum_solved_s"], color="#e07b7b",
                label=f"timeout × {TL}s")
        for i, v in enumerate(s["total"].values):
            ax.text(v, i, f" {fmt(float(v))}", va="center", fontsize=7)
        ax.set_xlabel("Tổng thời gian (s)")
        ax.set_title("Tổng thời gian giải (giải được + phạt timeout)")
        ax.legend(fontsize=8)
        out.fig(fig, "bar_total_time")

    with section("boxplot"):
        # boxplot
        fig, ax = plt.subplots(figsize=(max(8, 0.7 * n_cfg + 2), 6))
        data = [np.log10(np.maximum(df[(df.label == c) & df.solved & df.instance.isin(geom_inst)]["wall"].to_numpy(), 1e-4)) for c in configs]
        ax.boxplot(data, showfliers=True)
        ax.set_xticks(range(1, n_cfg + 1))
        ax.set_xticklabels(configs, rotation=60, ha="right", fontsize=7)
        ax.set_ylabel("log10(thời gian s) - instance GEOM giải được")
        ax.set_title("Phân phối thời gian (boxplot)")
        out.fig(fig, "boxplot_time_GEOM")

    with section("heatmap"):
        # heatmap
        if geom_inst:
            H = P.loc[geom_inst]
            Hs = S.loc[geom_inst]
            fig, ax = plt.subplots(figsize=(max(8, 0.8 * n_cfg + 3), max(6, 0.28 * len(geom_inst) + 2)))
            im = ax.imshow(np.log10(np.maximum(H.to_numpy(float), 1e-4)), aspect="auto", cmap="RdYlGn_r")
            ax.set_xticks(range(n_cfg))
            ax.set_xticklabels(configs, rotation=60, ha="right", fontsize=7)
            ax.set_yticks(range(len(geom_inst)))
            ax.set_yticklabels([i.replace(".col", "") for i in geom_inst], fontsize=7)
            ax.grid(False)
            for i in range(len(geom_inst)):
                for j in range(n_cfg):
                    v = H.iloc[i, j]
                    if v == v:
                        ax.text(j, i, "TO" if not Hs.iloc[i, j] else fmt(float(v)), ha="center", va="center", fontsize=6)
            fig.colorbar(im, ax=ax, label="log10(s)", shrink=0.7)
            ax.set_title("Heatmap thời gian - họ GEOM (TO = timeout)")
            out.fig(fig, "heatmap_time_GEOM")

    with section("scalability"):
        # scalability
        fams = [f for f in ["GEOM", "GEOMa", "GEOMb"] if f in set(df.family)]
        if fams:
            fig, axs = plt.subplots(1, len(fams), figsize=(7 * len(fams), 6), squeeze=False)
            for ax, f in zip(axs[0], fams):
                for c in configs:
                    d = df[(df.label == c) & (df.family == f)].sort_values("V")
                    ax.plot(d["V"], d["wall_eff"], ls=lstyle[c], marker=mark[c], ms=3, color=color[c], label=c)
                    u = d[~d.solved]
                    ax.scatter(u["V"], u["wall_eff"], marker="x", color="red", s=30, zorder=5)
                ax.set_yscale("log")
                ax.set_xlabel("V")
                ax.set_ylabel("Thời gian (s)")
                ax.set_title(f"Scalability - {f} (x đỏ = timeout)")
            axs[0][0].legend(fontsize=6, ncol=2)
            out.fig(fig, "scalability_by_V")

    with section("scatter ref vs others"):
        # scatter ref vs others
        others = [c for c in configs if c != ref]
        if others:
            nc = 3
            nr = int(np.ceil(len(others) / nc))
            fig, axs = plt.subplots(nr, nc, figsize=(5.2 * nc, 5 * nr), squeeze=False)
            lo = max(1e-4, np.nanmin(P.to_numpy(float)) * 0.8)
            for k, o in enumerate(others):
                ax = axs[k // nc][k % nc]
                both = P[o].notna() & P[ref].notna()
                ax.scatter(P.loc[both, o], P.loc[both, ref], s=14, c=["tab:blue" if meta.loc[i, "isg"] else "tab:gray" for i in P.index[both]], alpha=.8)
                bad_ = both & (~S[o] | ~S[ref])
                ax.scatter(P.loc[bad_, o], P.loc[bad_, ref], marker="x", color="red", s=30)
                ax.plot([lo, TL * 1.3], [lo, TL * 1.3], "k-", lw=.8)
                ax.set_xscale("log")
                ax.set_yscale("log")
                ax.set_xlim(lo, TL * 1.3)
                ax.set_ylim(lo, TL * 1.3)
                ax.set_xlabel(o, fontsize=8)
                ax.set_ylabel(ref, fontsize=8)
                nb = int((P.loc[both, ref] * 1.1 < P.loc[both, o]).sum())
                nw = int((P.loc[both, o] * 1.1 < P.loc[both, ref]).sum())
                ax.set_title(f"ref nhanh hơn: {nb} | chậm hơn: {nw}", fontsize=8)
            for k in range(len(others), nr * nc):
                axs[k // nc][k % nc].axis("off")
            fig.suptitle(f"Scatter: Y = {ref} ; X = cấu hình khác. Điểm dưới đường chéo = ref nhanh hơn (x đỏ = có timeout)", y=1.0)
            fig.tight_layout()
            out.fig(fig, "scatter_ref_vs_others")

    with section("plain vs incremental scatter"):
        # plain vs incremental scatter
        if pairs:
            nc = min(3, len(pairs))
            nr = int(np.ceil(len(pairs) / nc))
            fig, axs = plt.subplots(nr, nc, figsize=(5.2 * nc, 5 * nr), squeeze=False)
            for k, (lp, li) in enumerate(pairs):
                ax = axs[k // nc][k % nc]
                both = P[lp].notna() & P[li].notna()
                ax.scatter(P.loc[both, lp], P.loc[both, li], s=14, alpha=.8)
                bad_ = both & (~S[lp] | ~S[li])
                ax.scatter(P.loc[bad_, lp], P.loc[bad_, li], marker="x", color="red", s=30)
                ax.plot([1e-4, TL * 1.3], [1e-4, TL * 1.3], "k-", lw=.8)
                ax.set_xscale("log")
                ax.set_yscale("log")
                ax.set_xlim(1e-3, TL * 1.3)
                ax.set_ylim(1e-3, TL * 1.3)
                ax.set_xlabel(lp, fontsize=8)
                ax.set_ylabel(li, fontsize=8)
                ax.set_title("dưới đường chéo = incremental nhanh hơn", fontsize=8)
            for k in range(len(pairs), nr * nc):
                axs[k // nc][k % nc].axis("off")
            fig.tight_layout()
            out.fig(fig, "scatter_plain_vs_incremental")

    with section("speedup bar (ref vs baseline per instance) + SGM speedup mọi cấu hình"):
        # speedup bar (ref vs baseline per instance) + SGM speedup mọi cấu hình
        if nt_geom and ref != base:
            r = np.log2(P.loc[nt_geom, base] / P.loc[nt_geom, ref])
            fig, ax = plt.subplots(figsize=(max(9, 0.35 * len(nt_geom) + 3), 5))
            ax.bar(range(len(r)), r.values, color=np.where(r.values >= 0, "tab:green", "tab:red"))
            ax.set_xticks(range(len(r)))
            ax.set_xticklabels([i.replace(".col", "") for i in r.index], rotation=80, fontsize=7)
            ax.axhline(0, color="k", lw=.8)
            ax.set_ylabel("log2(time baseline / time ref)")
            ax.set_title(f"Speedup của {ref} so với {base} (GEOM nontrivial; >0: ref nhanh hơn)")
            out.fig(fig, "speedup_ref_vs_baseline")
        fig, ax = plt.subplots(figsize=(9, max(4, 0.35 * n_cfg + 1.5)))
        s = ssum["SGM_speedup_hard"].dropna().sort_values()
        ax.barh(s.index, s.values, color=["tab:green" if v >= 1 else "tab:red" for v in s.values])
        ax.axvline(1, color="k", lw=.8)
        ax.set_xscale("log")
        ax.set_title(f"SGM speedup trên instance khó so với {base} (>1: nhanh hơn)")
        out.fig(fig, "speedup_summary_all_configs")

    with section("vars / clauses"):
        # vars / clauses
        sel = [i for i in P.loc[geom_inst].median(axis=1).sort_values(ascending=False).index[:6]]
        if sel:
            for nm, M in [("vars", Vp), ("clauses", Cp)]:
                fig, ax = plt.subplots(figsize=(max(10, 1.6 * len(sel) + 2), 5.5))
                M.loc[sel].plot.bar(ax=ax, logy=True, width=0.85, color=[color[c] for c in configs])
                ax.set_xticklabels([i.replace(".col", "") for i in sel], rotation=0)
                ax.legend(fontsize=6, ncol=3)
                ax.set_title(f"Số {nm} trên 6 instance khó nhất")
                out.fig(fig, f"bar_{nm}_hard_instances")
        fig, axs = plt.subplots(1, 2, figsize=(15, 6))
        for ax, col in zip(axs, ["clauses", "vars"]):
            for c in configs:
                d = df[(df.label == c) & df.solved]
                ax.scatter(d[col], d["wall"], s=10, color=color[c], label=c, alpha=.7)
            ax.set_xscale("log")
            ax.set_yscale("log")
            ax.set_xlabel(col)
            ax.set_ylabel("Thời gian (s)")
            ax.set_title(f"{col} vs thời gian")
        axs[0].legend(fontsize=6, ncol=2)
        out.fig(fig, "scatter_size_vs_time")

    with section("encode vs solve"):
        # encode vs solve
        if len(es):
            fig, ax = plt.subplots(figsize=(9, max(3, 0.5 * len(et) + 1.5)))
            et[["sum_encoding_s", "sum_solving_s"]].plot.barh(stacked=True, ax=ax, color=["#f2a65a", "#4a7fb5"])
            ax.set_title("Tổng thời gian encode vs solve")
            out.fig(fig, "stacked_encoding_vs_solving")

    with section("xuất Excel + README"):
        # ---------------------------------------------------------------- xuất Excel + README
        xl = Path(a.out) / "BCP_tables.xlsx"
        out.excel(xl)
        print(f"\nXong. Kết quả trong: {Path(a.out).resolve()}")
        print(f"  - Excel tổng hợp : {xl.name} ({len(out.tables)} sheet + INDEX)")
        print(f"  - Bảng PNG       : tables_png/ | CSV: csv/ | Đồ thị: charts/")
        print("\n=== TÓM TẮT (01_summary_all) ===")
        with pd.option_context("display.width", 200, "display.max_columns", 30):
            print(summ_all[["n_inst", "solved", "timeouts", "PAR2_mean", "SGM_s", "median_s",
                            "sum_solved_s", "sum_total_s"]].round(3))


    if FAILED:
        print(f"\n[!] {len(FAILED)} phần bị bỏ qua do thiếu dữ liệu: " + "; ".join(FAILED))
    else:
        print("\nTất cả các phần đều chạy thành công.")


if __name__ == "__main__":
    main()