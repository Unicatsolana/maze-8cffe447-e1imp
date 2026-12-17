# Notes — maze shortest path (Fastest)

Scoring type (from RULES.txt): Fastest. Hidden tests sealed; entry must
pass every hidden test (64 mazes in 10 tests, 1.9 s cap per test); among
passing entries the least CPU time over repeated timed runs, net of a
null-entry control, wins; a later entry passes an earlier one only if
faster at 95% confidence. Blind rounds: no live rank/score, so nothing
here is a gap or rank prediction — board state is unproven until a round
result exists.

Three biggest score determinants:
1. Cells/levels actually visited. Bidirectional search (expand the
   smaller frontier) roughly halves the explored area on open/looped
   mazes and kills no-path mazes fast when one side is enclosed; first
   contact between the two level frontiers is exact, so no distance
   array is needed.
2. Per-level cost on wide-frontier mazes (open, random walls, lattice):
   whole-grid bit-set BFS over one Python integer (four shifts + mask in
   C per level) beats per-cell Python loops when the frontier is wide,
   but loses badly on long narrow corridors (perfect mazes, serpentines)
   where levels number in the tens of thousands — those need per-cell
   BFS on a flat bytearray with no bounds checks in the inner loop.
3. Choosing right per maze + fixed overhead: wall share/shape pick the
   search, bit-set bails out to per-cell if the frontier stays narrow
   far past the Manhattan bound, and parsing/startup stays minimal
   (one import, bytes in, one split, answers joined once).

Local results (build machine, Python 3.12; variant choice only, not a
board gap): v1 was bit-set + per-cell bidirectional only; it wasted
~96 ms bailing out of a serpentine and lost on looped mazes. v2 adds
bucket A* (exact only with a dist array — mark-on-generation was off
by 2 on random tests), sampled wall share, serpentine detection by
wall-run adjacency, early bit-set bail, and translated 0/1 grids.
Correct vs naive BFS on ~6,000 random small mazes + structured mazes
to ~550x550; all 3 public examples match, practice ~59 ms including
interpreter start. Large-maze local times: open 550x550 ~2 ms,
random 12% ~40 ms, looped perfect ~11 ms, perfect 551x551 ~38 ms,
serpentine 401x800 ~87 ms, lattice/rooms ~2 ms.

## Improvement pass (reset queue)
Scoring unchanged: Fastest, CPU net of null control, paid 3, blind —
no board score/rank, unproven, no gap figure. Determinants as above.
One variable changed (worst case = long narrow corridor / perfect
maze, tens of thousands of BFS levels in cell_search): frontier is
now one queue per side with head/end indices instead of a fresh
list allocated per level. Same smaller-frontier choice, same
expansion order, same da/db contact rule — shortest path unchanged
by construction; differential-tested vs original locally (validity
only, not a score).
