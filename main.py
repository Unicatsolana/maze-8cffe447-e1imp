import os

# Maze text -> bit string: '#' and '\n' become '0', '.', 'S', 'E' become '1'.
BITS = bytes(48 if i in (35, 10) else 49 for i in range(256))
# Maze text -> 0 for open cells, 1 for walls and row-ending newlines.
WALL = bytes(1 if i in (35, 10) else 0 for i in range(256))


def cell_search(m, w, s, t):
    """Bidirectional BFS on a flat bytearray, one level at a time,
    expanding the smaller frontier. The newline ending each row is the
    wall column and a padding row of walls absorbs moves off the top,
    left and bottom edges, so the inner loop needs no bounds checks.
    Visited cells are marked 2 (from S) or 3 (from E); the first
    contact with the other side's cells gives the exact answer, so no
    distance array is kept."""
    g = bytearray(m).translate(WALL)
    g += b"\x01" * w
    g[s] = 2
    g[t] = 3
    # One queue per side, head/end indices marking the current frontier:
    # no fresh list per level (a serpentine has tens of thousands).
    fa = [s]
    fb = [t]
    ha = hb = 0
    ea = eb = 1
    da = db = 0
    while ha < ea and hb < eb:
        if ea - ha <= eb - hb:
            da += 1
            app = fa.append
            while ha < ea:
                u = fa[ha]
                ha += 1
                v = u - 1
                c = g[v]
                if not c:
                    g[v] = 2
                    app(v)
                elif c == 3:
                    return da + db
                v = u + 1
                c = g[v]
                if not c:
                    g[v] = 2
                    app(v)
                elif c == 3:
                    return da + db
                v = u - w
                c = g[v]
                if not c:
                    g[v] = 2
                    app(v)
                elif c == 3:
                    return da + db
                v = u + w
                c = g[v]
                if not c:
                    g[v] = 2
                    app(v)
                elif c == 3:
                    return da + db
            ea = len(fa)
        else:
            db += 1
            app = fb.append
            while hb < eb:
                u = fb[hb]
                hb += 1
                v = u - 1
                c = g[v]
                if not c:
                    g[v] = 3
                    app(v)
                elif c == 2:
                    return da + db
                v = u + 1
                c = g[v]
                if not c:
                    g[v] = 3
                    app(v)
                elif c == 2:
                    return da + db
                v = u - w
                c = g[v]
                if not c:
                    g[v] = 3
                    app(v)
                elif c == 2:
                    return da + db
                v = u + w
                c = g[v]
                if not c:
                    g[v] = 3
                    app(v)
                elif c == 2:
                    return da + db
            eb = len(fb)
    return -1


def bit_search(m, w, s, t, manhattan):
    """Bidirectional BFS over one Python integer: a bit per byte of the
    maze text, newline bytes acting as the wall column. Each level is
    four shifts and a mask, all in C, which wins while the frontier is
    wide. First contact with the other frontier is exact. Returns None
    to bail out when the frontier stays narrow — a long corridor,
    where per-cell search is far cheaper than whole-grid bit work."""
    n = len(m)
    rem = int(m.translate(BITS), 2)
    fa = 1 << (n - 1 - s)
    fb = 1 << (n - 1 - t)
    rem ^= fa | fb
    da = db = 0
    while fa and fb:
        da += 1
        raw = (fa << 1) | (fa >> 1) | (fa << w) | (fa >> w)
        if raw & fb:
            return da + db
        fa = raw & rem
        rem ^= fa
        if not fa:
            return -1
        db += 1
        raw = (fb << 1) | (fb >> 1) | (fb << w) | (fb >> w)
        if raw & fa:
            return da + db
        fb = raw & rem
        rem ^= fb
        if not fb:
            return -1
        if n > 30000:
            if da == 64:
                if fa.bit_count() + fb.bit_count() < 16:
                    return None
            elif da > manhattan and not da & 63:
                if fa.bit_count() + fb.bit_count() < 24:
                    return None
    return -1


def astar_search(m, w, s, t, manhattan):
    """A* with the row/column distance to E as estimate. A step raises
    f = g + h by 0 or 2, so entries live in buckets by f: the current
    bucket is a stack (toward-E neighbours pushed last, popped first,
    so the search dives along a shortest route when one is open), the
    f+2 bucket is the next list, and rare late buckets (a better g
    found after its f level passed) go through a small heap of bucket
    keys. Entries pack cell, row, column and g into one integer.
    Returns None to bail out when the search sprawls — many pops, or f
    far past the Manhattan bound — where plain searches win."""
    g = bytearray(m).translate(WALL)
    g += b"\x01" * w
    sr, sc = divmod(s, w)
    tr, tc = divmod(t, w)
    dist = [-1] * (len(m) + w)
    dist[s] = 0
    buckets = {}
    heap = []
    cur = [s << 41 | sr << 30 | sc << 19]
    nxt = []
    f = manhattan
    nxt_f = f + 2
    f_cap = manhattan + 384
    pops = 0
    dw = w << 41
    while cur or nxt or heap:
        if not cur:
            if nxt and (not heap or heap[0] > nxt_f):
                cur, nxt = nxt, []
                f = nxt_f
                nxt_f = f + 2
            else:
                # Pop the smallest late-bucket key from the heap.
                f = heap[0]
                last = heap.pop()
                if heap:
                    heap[0] = last
                    i = 0
                    while True:
                        j = 2 * i + 1
                        if j >= len(heap):
                            break
                        if j + 1 < len(heap) and heap[j + 1] < heap[j]:
                            j += 1
                        if heap[j] >= heap[i]:
                            break
                        heap[i], heap[j] = heap[j], heap[i]
                        i = j
                cur = buckets.pop(f, [])
                if not cur:
                    continue
            if f > f_cap:
                return None
        while cur:
            pack = cur.pop()
            pops += 1
            if pops > 60000:
                return None
            u = pack >> 41
            r = (pack >> 30) & 2047
            c = (pack >> 19) & 2047
            gu = pack & 524287
            if dist[u] != gu:
                continue
            if u == t:
                return gu
            ng = gu + 1
            ef = gu + abs(r - tr) + abs(c - tc)
            # Away-row, away-column, toward-column, toward-row, so the
            # stack pops toward-E neighbours first.
            if tr >= sr:
                row = ((-w, pack - dw - (1 << 30) + 1, 1 if r < tr else -1),
                       (w, pack + dw + (1 << 30) + 1, -1 if r < tr else 1))
            else:
                row = ((w, pack + dw + (1 << 30) + 1, 1 if r > tr else -1),
                       (-w, pack - dw - (1 << 30) + 1, -1 if r > tr else 1))
            if tc >= sc:
                col = ((-1, pack - (1 << 41) - (1 << 19) + 1,
                        1 if c < tc else -1),
                       (1, pack + (1 << 41) + (1 << 19) + 1,
                        -1 if c < tc else 1))
            else:
                col = ((1, pack + (1 << 41) + (1 << 19) + 1,
                        1 if c > tc else -1),
                       (-1, pack - (1 << 41) - (1 << 19) + 1,
                        -1 if c > tc else 1))
            for off, npack, dh in (row[0], col[0], col[1], row[1]):
                v = u + off
                if not g[v]:
                    dv = dist[v]
                    if dv < 0 or ng < dv:
                        dist[v] = ng
                        nf = ef if dh < 0 else ef + 2
                        if nf == f:
                            cur.append(npack)
                        elif nf == nxt_f:
                            nxt.append(npack)
                        else:
                            b = buckets.get(nf)
                            if b is None:
                                buckets[nf] = [npack]
                                heap.append(nf)
                                i = len(heap) - 1
                                while i > 0:
                                    p = (i - 1) // 2
                                    if heap[p] <= heap[i]:
                                        break
                                    heap[p], heap[i] = heap[i], heap[p]
                                    i = p
                            else:
                                b.append(npack)
    return -1


def solve(m):
    nl = m.find(b"\n")
    cols = nl if nl >= 0 else len(m)
    w = cols + 1
    n = len(m)
    s = m.find(b"S")
    t = m.find(b"E")
    sr, sc = divmod(s, w)
    tr, tc = divmod(t, w)
    manhattan = abs(sr - tr) + abs(sc - tc)
    if manhattan == 1:
        return 1
    if n < 3000:
        # Small mazes: fixed overhead decides, except a long thin
        # corridor, where whole-grid bit levels are nearly free.
        if manhattan > 256:
            return bit_search(m, w, s, t, manhattan)
        return cell_search(m, w, s, t)
    # Wall share from three samples: a full count costs over a
    # millisecond on a large maze and only picks the search.
    if n > 24576:
        half = n // 2
        sample = m[:8192] + m[half:half + 8192] + m[-8192:]
    else:
        sample = m
    walls = sample.count(b"#")
    density = walls / len(sample)
    if density >= 0.40 or sample.count(b"##") * 5 > walls * 2:
        # Perfect mazes and dense walls (narrow frontier, path possibly
        # tens of thousands of levels), and serpentines (long wall
        # runs): per-cell search.
        return cell_search(m, w, s, t)
    ans = astar_search(m, w, s, t, manhattan)
    if ans is None:
        if density < 0.34:
            ans = bit_search(m, w, s, t, manhattan)
            if ans is None:
                ans = cell_search(m, w, s, t)
        else:
            ans = cell_search(m, w, s, t)
    return ans


def main():
    in_dir = os.environ.get("MAKEFUN_INPUT_DIR", "/input")
    out_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    name = os.listdir(in_dir)[0]
    with open(os.path.join(in_dir, name), "rb") as fh:
        data = fh.read()
    answers = [str(solve(m.rstrip(b"\n"))) for m in data.split(b"\n\n")]
    out_name = name[:-3] + ".out" if name.endswith(".in") else name + ".out"
    with open(os.path.join(out_dir, out_name), "w") as fh:
        fh.write("\n".join(answers) + "\n")


main()
