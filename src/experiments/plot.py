"""So sánh kết quả thực nghiệm (CSV) của bạn với thực nghiệm của người khác.

Dùng:
    from src.experements.plot import ExperimentPlotter

    p = ExperimentPlotter(
        mine="1G-I-y-0-0_CaDiCaL_2026-08-13-13-16-40.csv",
        other="bcp_cnf-incremental_encoder-ladder_t3600s_20261113-0057.csv",
        mine_label="Của tôi (1G, CaDiCaL)",
        other_label="Ladder (incremental)",
    )
    p.plot_all()  # mặc định lưu vào plots/ cùng cấp với src/

Hoặc chạy trực tiếp:
    python -m src.experements.plot MINE.csv OTHER.csv [-o thư_mục_khác]
"""

from __future__ import annotations

import argparse
from pathlib import Path

import matplotlib

matplotlib.use("Agg")  # không cần màn hình, chỉ lưu file
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

# Ánh xạ tên cột của từng định dạng CSV -> schema chung.
_SCHEMAS = {
    # File do runner của bạn sinh ra (có nhiều lần chạy / run_id)
    "mine": {
        "name": "instance",
        "V": "V",
        "E": "E",
        "span": "span",
        "variables": "vars",
        "clauses": "clauses",
        "status": "status",
        "time_used": "time",
    },
    # File của người khác
    "other": {
        "instance": "instance",
        "V": "V",
        "E": "E",
        "span": "span",
        "vars": "vars",
        "clauses": "clauses",
        "status": "status",
        "wall": "time",
    },
}

_OPTIMAL = {"optimal", "OPTIMAL"}

# Thư mục plots/ nằm cùng cấp với src/ (src/experements/plot.py -> parents[2])
PLOTS_DIR = Path(__file__).resolve().parents[2] / "plots"


class ExperimentPlotter:
    """Đọc 2 file CSV thực nghiệm, chuẩn hoá và vẽ các đồ thị so sánh."""

    def __init__(
        self,
        mine: str | Path,
        other: str | Path,
        mine_label: str = "Của tôi",
        other_label: str = "Người khác",
        time_limit: float | None = 3600.0,
        mine_time_col: str = "time_used",
        agg: str = "median",
    ):
        """
        mine_time_col: cột thời gian của file "mine" dùng để so sánh
            ("time_used" = mã hoá + giải; "total_solving_time" = chỉ giải).
        agg: cách gộp nhiều lần chạy (run_id) của cùng một instance.
        """
        self.mine_label = mine_label
        self.other_label = other_label
        self.time_limit = time_limit
        self.agg = agg

        mine_schema = dict(_SCHEMAS["mine"])
        for k in [k for k, v in mine_schema.items() if v == "time"]:
            del mine_schema[k]
        mine_schema[mine_time_col] = "time"

        self.mine = self._load(mine, mine_schema)
        self.other = self._load(other, _SCHEMAS["other"])
        self.df = self._merge()

    # ------------------------------------------------------------------ data
    def _load(self, path, schema: dict) -> pd.DataFrame:
        raw = pd.read_csv(path)
        missing = [c for c in schema if c not in raw.columns]
        if missing:
            raise ValueError(f"{path}: thiếu cột {missing}")
        df = raw[list(schema)].rename(columns=schema)
        df["optimal"] = df["status"].isin(_OPTIMAL)

        # Gộp các lần chạy lặp lại: số -> median/mean, status -> optimal nếu mọi lần đều optimal
        num = ["V", "E", "span", "vars", "clauses", "time"]
        grouped = df.groupby("instance", sort=False)
        out = grouped[num].agg(self.agg)
        out["optimal"] = grouped["optimal"].all()
        out["runs"] = grouped.size()
        return out.reset_index()

    def _merge(self) -> pd.DataFrame:
        df = self.mine.merge(
            self.other, on="instance", suffixes=("_mine", "_other"), how="inner"
        )
        df["V"] = df["V_mine"]
        df["E"] = df["E_mine"]
        df["speedup"] = df["time_other"] / df["time_mine"]  # >1: bản của bạn nhanh hơn
        df["span_diff"] = df["span_mine"] - df["span_other"]
        return df.sort_values(["V", "E"]).reset_index(drop=True)

    def summary(self) -> pd.DataFrame:
        """Bảng tóm tắt nhanh để in ra / kiểm tra."""
        d = self.df
        rows = {
            "số instance chung": len(d),
            f"tổng thời gian {self.mine_label} (s)": d["time_mine"].sum(),
            f"tổng thời gian {self.other_label} (s)": d["time_other"].sum(),
            "số instance bản của bạn nhanh hơn": int((d["speedup"] > 1).sum()),
            "speedup trung vị": d["speedup"].median(),
            "speedup trung bình hình học": float(np.exp(np.log(d["speedup"]).mean())),
            "số instance span khác nhau": int((d["span_diff"] != 0).sum()),
        }
        return pd.Series(rows, name="value").to_frame()

    # ----------------------------------------------------------------- plots
    def _style(self, ax, title, xlabel, ylabel):
        ax.set_title(title)
        ax.set_xlabel(xlabel)
        ax.set_ylabel(ylabel)
        ax.grid(True, which="both", alpha=0.3)

    def plot_scatter(self, ax=None):
        """Mỗi điểm = 1 instance; dưới đường chéo = bản của bạn nhanh hơn."""
        ax = ax or plt.subplots(figsize=(6, 6))[1]
        d = self.df
        lo = min(d["time_mine"].min(), d["time_other"].min()) * 0.7
        hi = max(d["time_mine"].max(), d["time_other"].max()) * 1.5
        if self.time_limit:
            hi = max(hi, self.time_limit)
        ax.scatter(d["time_other"], d["time_mine"], s=22, alpha=0.8)
        ax.plot([lo, hi], [lo, hi], "k--", lw=1, label="y = x")
        ax.plot([lo, hi], [lo / 10, hi / 10], ":", color="gray", lw=1, label="nhanh hơn 10×")
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        self._style(
            ax,
            "So sánh thời gian từng instance",
            f"{self.other_label} (s)",
            f"{self.mine_label} (s)",
        )
        ax.legend()
        return ax

    def plot_cactus(self, ax=None):
        """Cactus plot: số instance giải được theo thời gian."""
        ax = ax or plt.subplots(figsize=(7, 5))[1]
        for label, col, opt in (
            (self.mine_label, "time_mine", "optimal_mine"),
            (self.other_label, "time_other", "optimal_other"),
        ):
            t = np.sort(self.df.loc[self.df[opt], col].to_numpy())
            ax.step(t, np.arange(1, len(t) + 1), where="post", label=label)
        ax.set_xscale("log")
        self._style(ax, "Cactus plot", "Thời gian (s)", "Số instance giải tối ưu")
        ax.legend()
        return ax

    def plot_time_by_instance(self, ax=None):
        """Thời gian từng instance (sắp theo kích thước đồ thị)."""
        ax = ax or plt.subplots(figsize=(12, 5))[1]
        d = self.df
        x = np.arange(len(d))
        w = 0.4
        ax.bar(x - w / 2, d["time_mine"], w, label=self.mine_label)
        ax.bar(x + w / 2, d["time_other"], w, label=self.other_label)
        ax.set_yscale("log")
        ax.set_xticks(x)
        ax.set_xticklabels(d["instance"].str.replace(".col", "", regex=False), rotation=90, fontsize=7)
        self._style(ax, "Thời gian theo instance", "", "Thời gian (s)")
        ax.legend()
        return ax

    def plot_speedup(self, ax=None):
        """Speedup = time_other / time_mine; >1 nghĩa là bản của bạn nhanh hơn."""
        ax = ax or plt.subplots(figsize=(12, 4))[1]
        d = self.df
        colors = np.where(d["speedup"] >= 1, "tab:green", "tab:red")
        ax.bar(np.arange(len(d)), d["speedup"], color=colors)
        ax.axhline(1, color="k", lw=1)
        ax.set_yscale("log")
        ax.set_xticks(np.arange(len(d)))
        ax.set_xticklabels(d["instance"].str.replace(".col", "", regex=False), rotation=90, fontsize=7)
        self._style(ax, f"Speedup ({self.other_label} / {self.mine_label})", "", "Speedup (log)")
        return ax

    def plot_size(self, ax=None):
        """So sánh kích thước CNF (số biến, số mệnh đề) giữa 2 mã hoá."""
        if ax is None:
            _, ax = plt.subplots(1, 2, figsize=(11, 5))
        for a, key, name in ((ax[0], "vars", "Số biến"), (ax[1], "clauses", "Số mệnh đề")):
            x, y = self.df[f"{key}_other"], self.df[f"{key}_mine"]
            lo, hi = min(x.min(), y.min()) * 0.8, max(x.max(), y.max()) * 1.2
            a.scatter(x, y, s=22, alpha=0.8)
            a.plot([lo, hi], [lo, hi], "k--", lw=1)
            a.set_xscale("log")
            a.set_yscale("log")
            self._style(a, name, f"{self.other_label}", f"{self.mine_label}")
        return ax

    def plot_time_vs_size(self, ax=None):
        """Thời gian theo kích thước đồ thị (V)."""
        ax = ax or plt.subplots(figsize=(7, 5))[1]
        d = self.df
        ax.scatter(d["V"], d["time_mine"], s=22, label=self.mine_label)
        ax.scatter(d["V"], d["time_other"], s=22, marker="x", label=self.other_label)
        ax.set_yscale("log")
        self._style(ax, "Thời gian theo số đỉnh", "V", "Thời gian (s)")
        ax.legend()
        return ax

    # ------------------------------------------------------------------ main
    def plot_all(self, out_dir: str | Path = PLOTS_DIR, dpi: int = 150) -> list[Path]:
        """Vẽ và lưu mọi đồ thị vào out_dir. Trả về danh sách file đã lưu."""
        out = Path(out_dir)
        out.mkdir(parents=True, exist_ok=True)
        jobs = {
            "scatter_time": self.plot_scatter,
            "cactus": self.plot_cactus,
            "time_by_instance": self.plot_time_by_instance,
            "speedup": self.plot_speedup,
            "cnf_size": self.plot_size,
            "time_vs_V": self.plot_time_vs_size,
        }
        saved = []
        for name, fn in jobs.items():
            fn()
            fig = plt.gcf()
            fig.tight_layout()
            path = out / f"{name}.png"
            fig.savefig(path, dpi=dpi)
            plt.close(fig)
            saved.append(path)
        self.df.to_csv(out / "merged.csv", index=False)
        return saved


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("mine")
    ap.add_argument("other")
    ap.add_argument("-o", "--out", default=str(PLOTS_DIR))
    ap.add_argument("--mine-label", default="Của tôi")
    ap.add_argument("--other-label", default="Người khác")
    ap.add_argument("--mine-time-col", default="time_used", choices=["time_used", "total_solving_time"])
    ap.add_argument("--agg", default="median", choices=["median", "mean", "min"])
    args = ap.parse_args()

    p = ExperimentPlotter(
        args.mine, args.other, args.mine_label, args.other_label,
        mine_time_col=args.mine_time_col, agg=args.agg,
    )
    print(p.summary().to_string())
    for f in p.plot_all(args.out):
        print("saved", f)


if __name__ == "__main__":
    main()