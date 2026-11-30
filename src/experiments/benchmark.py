"""Benchmark nhiều solver trên nhiều instance cho bài toán BCP.

Mọi file kết quả được lưu trong thư mục <root>/result (cùng cấp với data/ và src/).
Tên file tự sinh thể hiện solver, encoder, timeout và thời điểm chạy, ví dụ:
    bcp_cnf-incremental_encoder-ladder__cp-cpsat_t300s_20261112-1530.csv

Ví dụ:
    python -m src.experiments.benchmark --data data/*.col --solvers cnf:plain cnf:incremental
    python -m src.experiments.benchmark --data data/ --solvers cnf:incremental:encoder=order cp:cpsat --timeout 300 --repeat 3 --clean
"""
import argparse
import copy
import csv
import glob
import hashlib
import multiprocessing as mp
import os
import queue
import re
import statistics
import sys
import time
from datetime import datetime

# benchmark.py nằm ở <root>/src/experiments/ nên gốc dự án là 2 cấp trên.
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

# Thư mục chứa toàn bộ file kết quả, cùng cấp với data/ và src/.
RESULT_DIR = os.path.join(ROOT, "result")

from src.data_reader.graph_reader import GraphReader
from src.bcp.bcp_validator import BCPValidator

import src.encoders.bcp_problem                       # noqa: F401  (đăng ký encoder)
from src.solvers import SolverFamilyFactory
import src.solvers.cnf                                # noqa: F401  (đăng ký họ solver "cnf")
import src.solvers.cp                                 # noqa: F401  (đăng ký họ solver "cp")
import src.solvers.mip                                # noqa: F401  (đăng ký họ solver "mip")


# ------------------------------------------------------------------ hàm dùng chung
def timed(func, *args, **kwargs):
    """Chạy func, trả về (kết quả, CPU time, wall time) tính bằng giây."""
    cpu0, wall0 = time.process_time(), time.perf_counter()
    result = func(*args, **kwargs)
    return result, time.process_time() - cpu0, time.perf_counter() - wall0


def lower_bound(graph) -> int:
    """Hai đỉnh kề nhau cần |f(u)-f(v)| >= w nên span >= w + 1."""
    return max((e.weight for e in graph.get_edges()), default=0) + 1


def greedy_ub(graph) -> int:
    """UB hợp lệ: tô từng đỉnh bằng màu nhỏ nhất không vi phạm với đỉnh đã tô."""
    adj = {v.id: [] for v in graph.get_vertices()}
    for e in graph.get_edges():
        adj[e.u.id].append((e.v.id, e.weight))
        adj[e.v.id].append((e.u.id, e.weight))

    color: dict[int, int] = {}
    for v in sorted(graph.get_vertices(), key=lambda x: -len(adj[x.id])):
        c = 1
        while not all(abs(c - color[u]) >= w for u, w in adj[v.id] if u in color):
            c += 1
        color[v.id] = c
    return max(color.values())


def default_time_limit(timeout: float) -> float:
    """--time-limit khi không đặt: dừng trước --timeout một khoảng nhỏ (tối đa 10 giây)
    để solver họ cp/mip tự trả nghiệm tốt nhất thay vì bị kill."""
    return timeout - min(10.0, timeout / 10)


def is_valid(graph, colors) -> bool:
    """Kiểm tra theo định nghĩa đề bài qua BCPValidator."""
    return BCPValidator.is_valid(graph, colors)


# ------------------------------------------------------------------ thống kê CNF
_VAR_NAMES = ("number_of_variables", "num_variables", "num_vars", "n_vars",
              "nvars", "nof_vars", "n_variables")
_CLAUSE_NAMES = ("number_of_clauses", "num_clauses", "n_clauses",
                 "nclauses", "nof_clauses", "n_cls")


def _read_attr(obj, names):
    """Lấy giá trị int từ method hoặc thuộc tính đầu tiên có trong obj."""
    for name in names:
        attr = getattr(obj, name, None)
        if attr is None:
            continue
        try:
            val = attr() if callable(attr) else attr
        except Exception:                          # noqa: BLE001
            continue
        if isinstance(val, int) and not isinstance(val, bool):
            return val
    return None


def _find_value(root, names, max_depth=2):
    """Duyệt theo chiều rộng các thuộc tính lồng nhau, trả về giá trị đầu tiên tìm thấy."""
    seen, level = set(), [root]
    for depth in range(max_depth + 1):
        nxt = []
        for obj in level:
            if id(obj) in seen:
                continue
            seen.add(id(obj))
            val = _read_attr(obj, names)
            if val is not None:
                return val
            if depth < max_depth and hasattr(obj, "__dict__"):
                for v in vars(obj).values():
                    if v is None or isinstance(v, (int, float, str, bytes, list, dict, set, tuple)):
                        continue
                    nxt.append(v)
        level = nxt
    return None


def cnf_stats(solver, with_clauses=True):
    """Số biến / mệnh đề (None nếu không tìm thấy).
    Lấy biến TRƯỚC vì đếm mệnh đề có thể encode lại và cấp thêm biến.
    Khi with_clauses=False tuyệt đối không gọi hàm đếm mệnh đề (có thể rất nặng)."""
    n_vars = _find_value(solver, _VAR_NAMES)
    n_clauses = _find_value(solver, _CLAUSE_NAMES) if with_clauses else None
    return {"vars": n_vars, "clauses": n_clauses}


def debug_attrs(solver):
    """Liệt kê thuộc tính của solver để chẩn đoán khi không tìm được thống kê."""
    try:
        return {k: type(v).__name__ for k, v in vars(solver).items()}
    except TypeError:
        return type(solver).__name__


# ------------------------------------------------------------------ chạy 1 lần
def _worker(q, family, strategy, graph, ub, lb, args):
    is_cnf = family == "cnf"
    try:
        solver = SolverFamilyFactory.create(family, strategy, graph, ub, lb, args)
        # Giữ span tốt nhất để nếu bị kill do timeout, process cha vẫn có lời giải.
        # Chỉ họ cnf mới lấy số biến (đếm mệnh đề có thể gọi lại encode() khá nặng).
        solver.on_improve = lambda span, ends: q.put(
            {"progress": True, "span": span, "ends": dict(ends),
             **(cnf_stats(solver, with_clauses=False) if is_cnf else {})})
        result, cpu, wall = timed(solver.run)

        # Tính thống kê sau khi đo thời gian nên không ảnh hưởng cpu/wall.
        stats, extra = {}, {}
        if is_cnf:
            stats = cnf_stats(solver)
            if stats["vars"] is None:
                extra["note"] = f"không tìm thấy thống kê CNF; solver attrs={debug_attrs(solver)}"
        q.put({"span": result.span, "ends": result.ends,
               "optimal": bool(result.proven_optimal), "cpu": cpu, "wall": wall,
               **stats, **extra})
    except Exception as exc:                           # noqa: BLE001
        q.put({"error": f"{type(exc).__name__}: {exc}"})


def run_once(family, strategy, graph, ub, lb, args, timeout):
    """Chạy solver trong process riêng để có thể kill khi quá thời gian."""
    ctx = mp.get_context("fork") if "fork" in mp.get_all_start_methods() else mp.get_context()
    q = ctx.Queue()
    p = ctx.Process(target=_worker, args=(q, family, strategy, graph, ub, lb, args))
    start = time.perf_counter()
    p.start()

    out, best = None, None
    while out is None:
        try:
            msg = q.get(timeout=0.2)
        except queue.Empty:
            if not p.is_alive():
                try:
                    msg = q.get(timeout=0.5)
                except queue.Empty:
                    msg = {"error": "solver process died"}
            elif timeout and time.perf_counter() - start > timeout:
                p.terminate()
                msg = {"timeout": True}
            else:
                continue

        if msg.get("progress"):        # lời giải trung gian: chỉ ghi nhớ, chưa kết thúc
            best = msg
            continue
        out = msg

    out["best"] = best                 # lời giải tốt nhất đã thấy (None nếu chưa có)
    p.join(timeout=2)
    if p.is_alive():
        p.kill()
    return out


# ------------------------------------------------------------------ tiện ích
def natural_key(path):
    """Khóa sắp xếp tự nhiên: 'g2.col' đứng trước 'g10.col'."""
    name = os.path.basename(path).lower()
    return [int(t) if t.isdigit() else t for t in re.split(r"(\d+)", name)]


def sort_files(files, order):
    if order == "size":
        return sorted(files, key=lambda f: (os.path.getsize(f), natural_key(f)))
    if order == "name":
        return sorted(files)
    return sorted(files, key=natural_key)      # natural (mặc định)


def expand_paths(patterns, order="natural"):
    files = []
    for pat in patterns:
        # Thử theo thư mục hiện tại trước, không có thì thử theo thư mục gốc dự án.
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
            raise SystemExit(
                f"Không tìm thấy dữ liệu cho '{pat}' "
                f"(đã thử: {', '.join(os.path.abspath(c) for c in candidates)})"
            )
        files += found
    # Sắp xếp lại toàn bộ danh sách (shell có thể đã bung glob theo thứ tự chữ cái).
    return sort_files(list(dict.fromkeys(files)), order)


# ------------------------------------------------------------------ đặt tên file kết quả
def spec_tag(spec):
    """'cnf:incremental:encoder=order,sat=glucose4' -> 'cnf-incremental_encoder-order_sat-glucose4'."""
    parts = spec.split(":", 2)
    tag = "-".join(parts[:2])
    if len(parts) == 3 and parts[2]:
        tag += "_" + parts[2].replace(",", "_").replace("=", "-")
    return re.sub(r"[^A-Za-z0-9._-]", "_", tag)


def timeout_tag(timeout):
    """300 -> 't300s', 0.5 -> 't0.5s', None -> 'tinf'."""
    if not timeout:
        return "tinf"
    return f"t{timeout:g}s"


def csv_prefix(specs, timeout, max_len=100):
    """Phần tên thể hiện solver + encoder + giới hạn thời gian (không gồm thời điểm chạy)."""
    tags = [spec_tag(s) for s in specs]
    body = "__".join(tags)
    if len(body) > max_len:
        digest = hashlib.md5("|".join(specs).encode()).hexdigest()[:6]
        body = "__".join(tags[:2]) + f"__plus{len(tags) - 2}_{digest}"
        body = body[:max_len + 20]
    return f"bcp_{body}_{timeout_tag(timeout)}"


def auto_csv_name(specs, timeout):
    """Ví dụ: bcp_cnf-incremental_encoder-order__cp-cpsat_t300s_20261112-1530.csv"""
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    return f"{csv_prefix(specs, timeout)}_{stamp}.csv"


def clean_old_results(specs, timeout, keep_path):
    """Xóa file kết quả cũ của CÙNG bộ solver/encoder VÀ cùng timeout.
    Không đụng tới file có timeout khác, bộ solver khác, file đặt tên tay hay file vừa tạo."""
    pattern = re.compile(rf"^{re.escape(csv_prefix(specs, timeout))}_\d{{8}}-\d{{4}}\.csv$")
    removed = []
    for fname in os.listdir(RESULT_DIR):
        full = os.path.join(RESULT_DIR, fname)
        if pattern.match(fname) and os.path.abspath(full) != os.path.abspath(keep_path):
            os.remove(full)
            removed.append(fname)
    return removed


def resolve_csv_path(csv_arg, specs, timeout):
    """Mọi file kết quả nằm trong <root>/result.
    Không truyền --csv thì tự đặt tên theo solver/encoder/timeout; đường dẫn tuyệt đối giữ nguyên."""
    if csv_arg is None:
        csv_arg = auto_csv_name(specs, timeout)
    if os.path.isabs(csv_arg):
        return csv_arg
    return os.path.join(RESULT_DIR, csv_arg)


def build_parser():
    parser = argparse.ArgumentParser(description="Benchmark các solver BCP")
    parser.add_argument("--data", nargs="+", default=["data/test.txt"],
                        help="file, thư mục hoặc glob pattern")
    parser.add_argument("--solvers", nargs="+",
                        default=["cnf:plain", "cnf:incremental"],
                        help="dạng họ:chiến_lược[:khóa=giá_trị,...]")
    parser.add_argument("--ub", type=int, default=None)
    parser.add_argument("--lb", type=int, default=None)
    parser.add_argument("--timeout", type=float, default=None,
                        help="giới hạn thời gian (giây) cho mỗi lần chạy")
    parser.add_argument("--time-limit", type=float, default=None,
                        help="giới hạn thời gian (giây) bên trong solver họ cp/mip; bỏ trống thì "
                             "lấy --timeout trừ một khoảng nhỏ để solver tự dừng, giữ nghiệm tốt nhất")
    parser.add_argument("--workers", type=int, default=8,
                        help="số luồng của solver họ cp/mip (SAT luôn chạy 1 luồng)")
    parser.add_argument("--repeat", type=int, default=1,
                        help="số lần lặp mỗi (instance, solver); lấy trung bình")
    parser.add_argument("--default-edge-weight", type=int, default=1,
                        help="trọng số cạnh cho file .col không ghi trọng số")
    parser.add_argument("--order", choices=["natural", "name", "size"], default="natural",
                        help="thứ tự đọc file: natural (g2 trước g10), name, size")
    parser.add_argument("--csv", default=None,
                        help="tên file CSV trong thư mục result/. Bỏ trống thì tự đặt tên "
                             "theo solver/encoder/timeout + thời gian chạy")
    parser.add_argument("--clean", action="store_true",
                        help="sau khi chạy xong, xóa file kết quả cũ của cùng bộ solver/encoder "
                             "và cùng timeout trong result/ (chỉ áp dụng khi tên file tự sinh)")
    parser.add_argument("--config", default=None,
                        help="đường dẫn tới file cấu hình YAML (vd: configs/bcp.yaml)")
    parser.add_argument("--list", action="store_true", help="liệt kê họ và chiến lược")

    for family in SolverFamilyFactory.all():
        family.add_arguments(parser)
    return parser


def parse_spec(spec, base_args):
    """'cnf:incremental' hoặc 'cnf:incremental:encoder=order,sat=glucose4'
    -> (family, strategy, args riêng cho lần chạy này)."""
    parts = spec.split(":", 2)
    if len(parts) < 2:
        raise SystemExit(f"Solver '{spec}' sai dạng, cần họ:chiến_lược[:khóa=giá_trị,...]")
    family, strategy = parts[0], parts[1]
    solver_args = copy.copy(base_args)

    if len(parts) == 3 and parts[2]:
        for item in parts[2].split(","):
            key, sep, value = item.partition("=")
            key = key.strip().replace("-", "_")
            if not sep or not hasattr(base_args, key):
                raise SystemExit(
                    f"Tham số '{item}' trong '{spec}' không hợp lệ. "
                    f"Xem tên tham số bằng: python -m src.experiments.benchmark --help"
                )
            current = getattr(base_args, key)
            if isinstance(current, bool):
                value = value.lower() in ("1", "true", "yes")
            elif isinstance(current, int):
                value = int(value)
            elif isinstance(current, float):
                value = float(value)
            setattr(solver_args, key, value)
    return family, strategy, solver_args


def fmt(x, nd=3):
    return "-" if x is None else f"{x:.{nd}f}"


# ------------------------------------------------------------------ chính
def main():
    args = build_parser().parse_args()

    if args.list:
        for name in SolverFamilyFactory.names():
            print(f"{name}: {SolverFamilyFactory.get(name).strategies()}")
        return

    if args.time_limit is None and args.timeout:
        args.time_limit = default_time_limit(args.timeout)

    # Tạo thư mục result/ (và thư mục con nếu --csv có dạng sub/out.csv).
    csv_path = resolve_csv_path(args.csv, args.solvers, args.timeout)
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)

    files = expand_paths(args.data, args.order)
    records = []   # mỗi phần tử: dict một dòng kết quả
    print(f"{len(files)} instance x {len(args.solvers)} solver x {args.repeat} lần lặp\n")

    for path in files:
        name = os.path.basename(path)
        graph = GraphReader(path, default_edge_weight=args.default_edge_weight).read()
        lb = args.lb if args.lb is not None else lower_bound(graph)
        ub = args.ub if args.ub is not None else greedy_ub(graph)
        n, m = len(graph.get_vertices()), len(graph.get_edges())
        print(f"== {name} | |V|={n} |E|={m} LB={lb} UB={ub}")

        spans = {}
        for spec in args.solvers:
            family, strategy, solver_args = parse_spec(spec, args)
            cpus, walls, last = [], [], None
            status, span = None, None

            for _ in range(args.repeat):
                last = run_once(family, strategy, graph, ub, lb, solver_args, args.timeout)
                if last.get("timeout"):
                    status = "TIMEOUT"
                    best = last.get("best")
                    if best and is_valid(graph, best["ends"]):
                        span = best["span"]
                        last["note"] = "best-so-far (chưa chứng minh tối ưu)"
                    break
                if "error" in last:
                    status = "ERROR"
                    break
                cpus.append(last["cpu"])
                walls.append(last["wall"])

            if status is None:
                span = last["span"]
                if span is None:
                    status = "INFEASIBLE"
                elif not is_valid(graph, last["ends"]):
                    status = "INVALID"
                else:
                    status = "optimal" if last["optimal"] else "valid"
                    if last["optimal"]:
                        spans[spec] = span

            cpu = statistics.mean(cpus) if cpus else None
            wall = statistics.mean(walls) if walls else (args.timeout if status == "TIMEOUT" else None)
            note = (last.get("error") or last.get("note") or "") if last else ""

            # Thống kê CNF: ưu tiên kết quả cuối, nếu không có (timeout) thì lấy lần cải thiện cuối.
            src = last if last and last.get("vars") is not None else (last or {}).get("best") or {}
            n_vars, n_clauses = src.get("vars"), src.get("clauses")

            records.append({"instance": name, "V": n, "E": m, "LB": lb, "UB": ub,
                            "solver": spec, "span": span, "vars": n_vars,
                            "clauses": n_clauses, "cpu": cpu, "wall": wall,
                            "status": status, "error": note})
            print(f"   {spec:<34}span={str(span):>5}  vars={str(n_vars if n_vars is not None else '-'):>9}  "
                  f"clauses={str(n_clauses if n_clauses is not None else '-'):>10}  "
                  f"cpu={fmt(cpu):>9}  wall={fmt(wall):>9}  {status} {note}")

        if len(set(spans.values())) > 1:
            print(f"   !! CẢNH BÁO: span tối ưu khác nhau: {spans}")
        print()

    if not records:
        print("Không có kết quả nào.")
        return

    # ---------------------------------------------------------- lưu CSV
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(records[0].keys()))
        writer.writeheader()
        writer.writerows(records)

    # Xóa kết quả cũ SAU khi file mới đã ghi xong, để nếu lần chạy lỗi thì không mất dữ liệu cũ.
    if args.clean:
        if args.csv is None:
            removed = clean_old_results(args.solvers, args.timeout, csv_path)
            print(f"Đã xóa {len(removed)} file kết quả cũ trong {RESULT_DIR}")
            for fname in removed:
                print(f"   - {fname}")
        else:
            print("--clean bị bỏ qua vì bạn tự đặt tên --csv (file cùng tên đã được ghi đè).")

    # ---------------------------------------------------------- tổng kết
    width = 110
    print("=" * width)
    print(f"{'Solver':<34}{'Solved':>8}{'Optimal':>9}{'Timeout':>9}{'Error':>7}"
          f"{'Avg wall':>11}{'Avg vars':>11}{'Avg clauses':>13}{'Wins':>6}")
    print("-" * width)

    # "thắng" = nhanh nhất trong số solver chứng minh tối ưu trên instance đó
    wins = {s: 0 for s in args.solvers}
    for inst in {r["instance"] for r in records}:
        opt = [r for r in records if r["instance"] == inst and r["status"] == "optimal"]
        if opt:
            wins[min(opt, key=lambda r: r["wall"])["solver"]] += 1

    for spec in args.solvers:
        rs = [r for r in records if r["solver"] == spec]
        solved = [r for r in rs if r["status"] in ("optimal", "valid")]
        optimal = [r for r in rs if r["status"] == "optimal"]
        tout = sum(r["status"] == "TIMEOUT" for r in rs)
        err = sum(r["status"] in ("ERROR", "INVALID") for r in rs)
        avg = statistics.mean(r["wall"] for r in optimal) if optimal else None
        vs = [r["vars"] for r in rs if r["vars"] is not None]
        cs = [r["clauses"] for r in rs if r["clauses"] is not None]
        avg_v = statistics.mean(vs) if vs else None
        avg_c = statistics.mean(cs) if cs else None
        print(f"{spec:<34}{len(solved):>8}{len(optimal):>9}{tout:>9}{err:>7}"
              f"{fmt(avg):>11}{fmt(avg_v, 0):>11}{fmt(avg_c, 0):>13}{wins[spec]:>6}")
    print("=" * width)
    print(f"Đã lưu chi tiết vào {csv_path}")


if __name__ == "__main__":
    main()