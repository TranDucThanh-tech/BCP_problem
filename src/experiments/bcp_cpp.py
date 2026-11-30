"""Chạy bcp-cpp (chương trình C++) trên nhiều instance và lưu kết quả vào <root>/result.

bcp dùng: bcp <filename> <method> [options]
method: 1G, 1L, 2G, 2L, Xa(no-cache), Xa(cache), X
Các chế độ như incremental, symmetry breaking, width là OPTION riêng, nên mỗi tổ hợp
(method + option) được coi là một cấu hình (config) và có một dòng riêng trong kết quả.

Cú pháp một config:  method            ví dụ  1G
                     method:option     ví dụ  "1G:-i -v y"   "Xa(cache):-w vary"

Lưu ý: mỗi method chỉ hỗ trợ một số giá trị của -v khi dùng -i (ví dụ 1G chỉ hỗ trợ y).
Dùng --probe để dò các tổ hợp hợp lệ trên máy bạn.

Ví dụ:
    python -m src.experiments.bcp_cpp --data data/GEOM20.col --probe
    python -m src.experiments.bcp_cpp --data data/GEOM20.col --configs "1G:-i -v y" --show
    python -m src.experiments.bcp_cpp --data data/ --timeout 300 \\
        --configs 1G "1G:-i -v y" 2G "Xa(cache):-w vary" "X:-w fixed"
    python -m src.experiments.bcp_cpp --data data/ --configs 1G 2G --opts="--use-symmetry-breaking"
"""
import argparse
import csv
import glob
import os
import re
import shlex
import statistics
import subprocess
import time
from datetime import datetime
from pathlib import Path

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
RESULT_DIR = os.path.join(ROOT, "result")
RAW_DIR = os.path.join(RESULT_DIR, "bcp_raw")      # lưu output thô của từng lần chạy

# SỬA đường dẫn này cho đúng máy bạn.
BCP_EXE = str(Path.home() / "Documents/BCP_problem/src/bcp-repo/build/bcp")

METHODS = ["1G", "1L", "2G", "2L", "Xa(no-cache)", "Xa(cache)", "X"]
NEEDS_WIDTH = ("X", "Xa(no-cache)", "Xa(cache)")
INC_VARS = ("x", "y", "both")

# Giá trị -v mà mỗi method hỗ trợ khi dùng -i.
# Chỉ điền những gì đã kiểm chứng bằng bcp thật: 1G -v y chạy được, -v x và -v both bị từ chối.
# Method nào chưa có trong dict thì script không chặn, bcp tự báo lỗi nếu không hỗ trợ.
# Chạy --probe để dò các method còn lại rồi dán kết quả vào đây.
SUPPORTED_V = {
    "1G": {"y"},
}

# Cột thời gian bcp tự báo: tên cột -> khóa trong output của bcp.
TIME_KEYS = {"time_used": "time_used",
             "encoding_time": "encoding_time",
             "solving_time": "total_solving_time"}


# ------------------------------------------------------------------ tiện ích
def natural_key(path):
    name = os.path.basename(path).lower()
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def expand_paths(patterns):
    files = []
    for pat in patterns:
        candidates = [pat] if os.path.isabs(pat) else [pat, os.path.join(ROOT, pat)]
        found = []
        for cand in candidates:
            if os.path.isdir(cand):
                found = glob.glob(os.path.join(cand, "*.col")) + glob.glob(os.path.join(cand, "*.txt"))
            else:
                found = glob.glob(cand)
            if found:
                break
        if not found:
            raise SystemExit(f"Không tìm thấy dữ liệu cho '{pat}'")
        files += found
    return sorted(dict.fromkeys(files), key=natural_key)


def graph_size(path):
    """Đếm đỉnh/cạnh từ file COL (dòng 'p edge N M' và các dòng 'e ...')."""
    n = m = None
    edges = 0
    try:
        with open(path) as f:
            for line in f:
                if line.startswith("p"):
                    parts = line.split()
                    n, m = int(parts[2]), int(parts[3])
                elif line.startswith("e"):
                    edges += 1
    except (OSError, ValueError, IndexError):
        pass
    return n, (m if m is not None else (edges or None))


def timeout_tag(timeout):
    return "tinf" if not timeout else f"t{timeout:g}s"


def safe(text):
    """Làm sạch chuỗi để dùng trong tên file: 'Xa(cache)' -> 'Xa_cache_'."""
    return re.sub(r"[^A-Za-z0-9._-]", "_", text)


def mean_or_none(values):
    values = [v for v in values if v is not None]
    return statistics.mean(values) if values else None


def fmt(x, nd=3):
    return "-" if x is None else f"{x:.{nd}f}"


# ------------------------------------------------------------------ cấu hình
def parse_config(spec, global_opts):
    """'1G:-i -v y' -> dict gồm method, tokens option, tên solver và các cột mô tả.
    Option chung (--opts) được nối vào sau option riêng của config."""
    method, _, own = spec.partition(":")
    method = method.strip()
    if method not in METHODS:
        raise SystemExit(f"Method '{method}' (trong '{spec}') không hợp lệ. "
                         f"Chọn trong: {METHODS}")
    tokens = shlex.split(own) + shlex.split(global_opts)

    def value_of(*flags):
        for i, t in enumerate(tokens):
            if t in flags and i + 1 < len(tokens):
                return tokens[i + 1]
        return None

    incremental = "-i" in tokens or "--incremental" in tokens
    var_inc = value_of("-v", "--variable-for-incremental")
    width = value_of("-w", "--width")

    # Kiểm tra sớm theo ràng buộc trong ./bcp -h và kết quả dò thực tế.
    if incremental and var_inc is None:
        raise SystemExit(f"Config '{spec}': chế độ incremental (-i) bắt buộc kèm -v x|y|both")
    if incremental and method in SUPPORTED_V and var_inc not in SUPPORTED_V[method]:
        raise SystemExit(f"Config '{spec}': {method} chỉ hỗ trợ -v {sorted(SUPPORTED_V[method])}, "
                         f"không hỗ trợ '{var_inc}'")
    if method in NEEDS_WIDTH and width is None:
        raise SystemExit(f"Config '{spec}': method {method} bắt buộc kèm -w vary|fixed")
    if method not in NEEDS_WIDTH and width is not None:
        raise SystemExit(f"Config '{spec}': -w chỉ dùng cho X và Xa, không dùng cho {method}")

    name = "bcpcpp:" + method + (":" + " ".join(tokens).replace(" ", "") if tokens else "")
    return {
        "spec": spec, "method": method, "tokens": tokens, "name": name,
        "incremental": incremental,
        "inc_var": var_inc if incremental else None,
        "width": width,
        "symmetry": "--use-symmetry-breaking" in tokens,
        "pairwise": "--use-pairwise" in tokens,
    }


# ------------------------------------------------------------------ phân tích output
def parse_output(stdout):
    """bcp in từng dòng 'khóa: giá trị'. Trả về dict các giá trị số."""
    kv = {}
    for line in stdout.splitlines():
        key, sep, val = line.partition(":")
        if not sep:
            continue
        val = val.strip()
        try:
            kv[key.strip()] = float(val) if ("." in val or "e" in val.lower()) else int(val)
        except ValueError:
            pass
    return kv


def classify(kv):
    """Suy ra (span, status) từ output của bcp."""
    span = kv.get("span")
    if kv.get("timed_out") == 1:
        return span, "TIMEOUT"          # bcp tự báo hết giờ (khi dùng -t)
    if span is None:
        return None, "UNPARSED"
    if kv.get("optimality_proven") == 1:
        return span, "optimal"
    return span, "valid"


# ------------------------------------------------------------------ chạy 1 lần
def build_cmd(path, cfg):
    """bcp <filename> <method> [options]
    Gọi bằng list nên tên method có ngoặc như Xa(no-cache) không bị shell hiểu sai."""
    return [BCP_EXE, path, cfg["method"]] + cfg["tokens"]


def run_once(cmd, timeout):
    start = time.perf_counter()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"timeout": True, "wall": timeout, "stdout": "", "stderr": "", "rc": None}
    return {"timeout": False, "wall": time.perf_counter() - start,
            "stdout": r.stdout, "stderr": r.stderr, "rc": r.returncode}


# ------------------------------------------------------------------ dò tổ hợp -v hợp lệ
def probe(path, timeout):
    """Chạy thử mọi tổ hợp (method, -v) trên một file, in bảng và đoạn code cho SUPPORTED_V.
    Nên dùng file nhỏ (ví dụ GEOM20) để dò nhanh."""
    timeout = timeout or 60
    print(f"Dò trên {os.path.basename(path)} (timeout {timeout:g}s mỗi lần)\n")
    print(f"{'method':<16}" + "".join(f"{'-v ' + v:>10}" for v in INC_VARS))
    print("-" * (16 + 10 * len(INC_VARS)))

    table = {}
    for method in METHODS:
        row = {}
        for v in INC_VARS:
            tokens = ["-i", "-v", v] + (["-w", "vary"] if method in NEEDS_WIDTH else [])
            res = run_once([BCP_EXE, path, method] + tokens, timeout)
            if res["timeout"]:
                row[v] = "?"                       # hết giờ nên chưa kết luận được
            elif res["rc"] == 0:
                row[v] = "OK"
            else:
                row[v] = "no"
        table[method] = row
        print(f"{method:<16}" + "".join(f"{row[v]:>10}" for v in INC_VARS))

    print("\nOK = chạy được, no = bcp từ chối, ? = hết giờ (thử lại với file nhỏ hơn hoặc --timeout lớn hơn)")
    print("\nDán đoạn này vào SUPPORTED_V trong bcp_cpp.py:\n")
    print("SUPPORTED_V = {")
    for method, row in table.items():
        if any(row[v] == "?" for v in INC_VARS):
            print(f"    # {method!r}: chưa kết luận được (có tổ hợp hết giờ)")
            continue
        ok = sorted(v for v in INC_VARS if row[v] == "OK")
        print(f"    {method!r}: {{{', '.join(repr(v) for v in ok)}}},")
    print("}")
    print("\nLưu ý: 'no' cũng có thể do lý do khác ngoài -v (ví dụ file lỗi). "
          "Nếu cả hàng đều 'no', chạy tay một lệnh để xem thông báo lỗi.")


# ------------------------------------------------------------------ chính
def main():
    ap = argparse.ArgumentParser(description="Chạy bcp-cpp và lưu kết quả",
                                 formatter_class=argparse.RawDescriptionHelpFormatter,
                                 epilog=__doc__)
    ap.add_argument("--data", nargs="+", default=["data/"],
                    help="file, thư mục hoặc glob pattern")
    ap.add_argument("--configs", nargs="+", default=["1G"],
                    help="một hoặc nhiều config dạng method hoặc 'method:option', "
                         "ví dụ 1G \"1G:-i -v y\" \"Xa(cache):-w vary\"")
    ap.add_argument("--opts", default="",
                    help='option chung cho MỌI config, ví dụ --opts="-t 60" '
                         '(nên viết có dấu = và ngoặc kép)')
    ap.add_argument("--timeout", type=float, default=3600,
                    help="giới hạn thời gian (giây) cho mỗi lần chạy, do Python kill")
    ap.add_argument("--repeat", type=int, default=1,
                    help="số lần lặp mỗi (instance, config); lấy trung bình")
    ap.add_argument("--csv", default=None,
                    help="tên file CSV trong result/. Bỏ trống thì tự đặt tên")
    ap.add_argument("--show", action="store_true",
                    help="chạy file đầu tiên với config đầu tiên, in output thô rồi thoát")
    ap.add_argument("--probe", action="store_true",
                    help="dò method nào hỗ trợ -v giá trị nào (dùng file đầu tiên), rồi thoát")
    args = ap.parse_args()

    if not os.path.isfile(BCP_EXE):
        raise SystemExit(f"Không thấy {BCP_EXE}. Sửa BCP_EXE ở đầu file.")

    files = expand_paths(args.data)

    # ---------------------------------------------------------- chế độ dò
    if args.probe:
        probe(os.path.abspath(files[0]), args.timeout)
        return

    configs = [parse_config(s, args.opts) for s in args.configs]
    names = [c["name"] for c in configs]
    if len(set(names)) != len(names):
        raise SystemExit("Có config bị trùng nhau, kiểm tra lại --configs")

    # ---------------------------------------------------------- chế độ xem output thô
    if args.show:
        cmd = build_cmd(os.path.abspath(files[0]), configs[0])
        print("Lệnh:", " ".join(shlex.quote(c) for c in cmd))
        res = run_once(cmd, args.timeout)
        print(f"exit={res['rc']} wall={res['wall']:.3f}s timeout={res['timeout']}")
        print("---- stdout ----\n" + res["stdout"])
        print("---- stderr ----\n" + res["stderr"])
        return

    os.makedirs(RAW_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    if args.csv:
        csv_name = args.csv
    else:
        tags = "__".join(safe(n) for n in names)
        csv_name = f"bcp_{tags[:100]}_{timeout_tag(args.timeout)}_{stamp}.csv"
    csv_path = csv_name if os.path.isabs(csv_name) else os.path.join(RESULT_DIR, csv_name)
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)

    print(f"{len(files)} instance x {len(configs)} config x {args.repeat} lần lặp\n")
    records = []

    for path in files:
        name = os.path.basename(path)
        n, m = graph_size(path)
        print(f"== {name} | |V|={n} |E|={m}")

        for cfg in configs:
            sname = cfg["name"]
            cmd = build_cmd(os.path.abspath(path), cfg)

            walls, kvs = [], []
            last, status, span, note = None, None, None, ""

            for _ in range(args.repeat):
                last = run_once(cmd, args.timeout)

                # Lưu output thô để kiểm tra / parse lại sau mà không cần chạy lại.
                raw = os.path.join(RAW_DIR, f"{safe(sname)}_{name}_{stamp}.txt")
                with open(raw, "w", encoding="utf-8") as f:
                    f.write(f"cmd: {' '.join(shlex.quote(c) for c in cmd)}\nexit: {last['rc']}\n"
                            f"--- stdout ---\n{last['stdout']}\n"
                            f"--- stderr ---\n{last['stderr']}\n")

                if last["timeout"]:
                    status = "TIMEOUT"
                    break
                if last["rc"] != 0:
                    status = "ERROR"
                    # Chỉ lấy dòng "Error: ..." đầu tiên, bỏ phần Usage dài phía sau.
                    err_lines = [l for l in last["stderr"].splitlines() if l.strip()]
                    note = (err_lines[0] if err_lines else last["stdout"].strip())[:200]
                    break

                kv = parse_output(last["stdout"])
                span_i, status_i = classify(kv)
                walls.append(last["wall"])
                kvs.append(kv)
                span, status = span_i, status_i
                if status_i == "TIMEOUT":      # bcp tự báo hết giờ
                    break

            # Span phải ổn định giữa các lần lặp; nếu không thì cảnh báo.
            spans = {k.get("span") for k in kvs}
            if len(spans) > 1:
                note = f"span khác nhau giữa các lần lặp: {sorted(s for s in spans if s is not None)}"

            kv = kvs[-1] if kvs else {}
            wall = mean_or_none(walls) if walls else (args.timeout if status == "TIMEOUT" else None)
            times = {col: mean_or_none([k.get(key) for k in kvs]) for col, key in TIME_KEYS.items()}

            records.append({"instance": name, "V": n, "E": m, "solver": sname,
                            "method": cfg["method"],
                            "incremental": cfg["incremental"], "inc_var": cfg["inc_var"],
                            "width": cfg["width"], "symmetry": cfg["symmetry"],
                            "pairwise": cfg["pairwise"],
                            "span": span, "wall": wall,
                            "time_used": times["time_used"],
                            "encoding_time": times["encoding_time"],
                            "solving_time": times["solving_time"],
                            "variables": kv.get("variables"),
                            "clauses": kv.get("clauses"),
                            "conflicts": kv.get("conflicts"),
                            "searches": kv.get("searches"),
                            "upper_bound": kv.get("upper_bound"),
                            "status": status, "error": note})
            print(f"   {sname:<38}span={str(span):>5}  wall={fmt(wall):>9}  "
                  f"used={fmt(times['time_used']):>9}  searches={str(kv.get('searches', '-')):>4}  "
                  f"{status} {note}")
        print()

    # ---------------------------------------------------------- cảnh báo span khác nhau
    by_inst = {}
    for r in records:
        if r["status"] == "optimal":
            by_inst.setdefault(r["instance"], {})[r["solver"]] = r["span"]
    for inst, d in by_inst.items():
        if len(set(d.values())) > 1:
            print(f"!! CẢNH BÁO {inst}: span tối ưu khác nhau giữa các config: {d}")

    # ---------------------------------------------------------- lưu CSV
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    # ---------------------------------------------------------- tổng kết
    width = 104
    print("=" * width)
    print(f"{'Solver':<40}{'Solved':>8}{'Optimal':>9}{'Timeout':>9}{'Error':>7}{'Unparsed':>10}"
          f"{'Avg wall':>11}")
    print("-" * width)
    for cfg in configs:
        rs = [r for r in records if r["solver"] == cfg["name"]]
        solved = [r for r in rs if r["status"] in ("optimal", "valid")]
        optimal = [r for r in rs if r["status"] == "optimal"]
        tout = sum(r["status"] == "TIMEOUT" for r in rs)
        err = sum(r["status"] == "ERROR" for r in rs)
        unp = sum(r["status"] == "UNPARSED" for r in rs)
        avg = mean_or_none([r["wall"] for r in optimal])
        print(f"{cfg['name']:<40}{len(solved):>8}{len(optimal):>9}{tout:>9}{err:>7}{unp:>10}"
              f"{fmt(avg):>11}")
    print("=" * width)
    print(f"Đã lưu: {csv_path}")
    print(f"Output thô: {RAW_DIR}")


if __name__ == "__main__":
    main()