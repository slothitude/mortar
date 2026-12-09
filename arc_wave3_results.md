# AGI-2 WAVE 3 -- THE AUDIT-NAMED OPERATORS (measured 2026-12-09)

Verdict line: wave-2 vocabulary 0/10 -> wave-3 extended vocabulary **0/10** on the
same seed-45 cohort (delta +0, all 10 abstentions honest). Wave-1 regression
clean (seed-42 sample 2/3, unchanged rules). 2,110 new settings searched,
0 false positives -- M13 held everywhere.

## 1. What was built (arc_draw.py, ops 16-21)

The semantic wave's abstention audit (f8eb824) named seven gap kinds; the six a
single `ground()` can express landed as operators under the standing contract:
numbers MEASURED from the input inside ground(), only discrete roles searched,
no-overwrite paint, tried LAST so every shipped vocabulary is unchanged.

| op | declared semantics | measured parameter | searched roles |
|----|--------------------|--------------------|----------------|
| `per_symbol_direction` | direction cues are COLOR-CODED: every single-cell marker moves in the direction its own color maps to; the symbol -> direction map is a per-task derivation (never a fixed table) | vacated cells restore to the input's modal background color; stopping measured against foreign ink | the map itself: 4 directions per symbol color (capped at 4 symbols -> <=512 maps x {to_block, one_step}) |
| `reflect_across_line` | the input contains a LINE -- the longest straight run of 2+ cells in the axis color, any of the four grid angles (horizontal / vertical / both diagonals) -- and every other ink cell reflects across it; the mirror may open where a reflection's own path crosses it | reflection centre = the run's own first cell (exact cell-centre maps on all four angles) | axis color x keep_source x open_line |
| `line_opens_at_crossing` | extended lines STOP at crossing ink and RESUME after it: full row/column stripes drawn with a gap at every foreign-ink cell instead of refusing | -- (stripe geometry is the marker's own position) | axis_rule x extent |
| `minority_orientation` | every two-cell two-color object (domino) has a state -- which of its colors reads first; minority dominoes swap to align | the target state = the input's measured majority state (ties -> inapplicable), or an explicit lead color | target: majority / lead=c |
| `corner_triangle_growth` | triangles grow from corners: the scattered markers are gathered into a filled right triangle anchored at a corner, legs along the two edges meeting there | leg = the MEASURED marker count (one parameter set grounds a different triangle per pair) | corner x color x clear_markers |
| `recolor_invented` | output-only colors: when every present-color rule failed, the recolor family also repaints scoped ink to a color ABSENT from the input | absent colors = 1..9 minus the train inputs' colors | absent color x scope {all, small<=2, medium 3-8, large>=9} |

All six smoke-tested on synthetic fixtures (move/stop/restore, all four mirror
angles, crossing gaps, majority/explicit/tied targets, marker-count legs,
absent-color repaints) before the cohort ran. One paint-law bug found and
fixed during testing (a second marker's stripe overwrote a first stripe's
cells); one mirror bug found and fixed (row/column run grouping inverted --
horizontal lines were invisible to the axis finder).

## 2. The cohort (probe-2's seed-45 cohort B, unchanged: all-pairs-structural new AGI-2 tasks)

Identical stack and external scorer as the wave-2 run; the only change is the
extended vocabulary.

| task | wave-2 | wave-3 | draw settings (was -> now) | new-op settings searched |
|------|--------|--------|---------------------------|--------------------------|
| 5792cb4d | abstained | abstained | 1872 -> 1986 | per_symbol 1 (skipped: 7 symbols > cap 4), reflect 32, open 4, minority 9, corner 64, invented 4 |
| 83b6b474 | abstained | abstained | 1232 -> 1335 | per_symbol 8, reflect 24, open 4, minority 7, corner 48, invented 12 |
| 902510d5 | abstained | abstained | 1362 -> 1452 | per_symbol 1 (skipped: >4 symbols), reflect 32, open 4, minority 9, corner 40, invented 4 |
| 99caaf76 | abstained | abstained | 2246 -> 2369 | per_symbol 1 (skipped: >4 symbols), reflect 36, open 4, minority 10, corner 72 |
| 84ba50d3 | abstained | abstained | 542 -> 618 | per_symbol 8, reflect 12, open 4, minority 4, corner 24, invented 24 |
| 17829a00 | abstained | abstained | 966 -> 1564 | per_symbol 512 (full 4-symbol map search), reflect 20, open 4, minority 6, corner 40, invented 16 |
| 7d7772cc | abstained | abstained | 1872 -> 1986 | per_symbol 1 (skipped: >4 symbols), reflect 32, open 4, minority 9, corner 64, invented 4 |
| f341894c | abstained | abstained | 736 -> 1325 | per_symbol 512 (full search), reflect 16, open 4, minority 5, corner 32, invented 20 |
| 79cce52d | abstained | abstained | 1682 -> 1908 | per_symbol 128, reflect 36, open 4, minority 10, corner 48 (invented: 0 absent colors exist) |
| e45ef808 | abstained | abstained | 508 -> 585 | per_symbol 2 (no single-cell markers), reflect 8, open 4, minority 3, corner 32, invented 28 |

Cohort totals: 13,018 -> 15,128 draw settings (+2,110), ~7 s wall, 0 LLM calls.
Operator verdicts across the cohort: every new setting returned "no"
(per_symbol_direction 1170 searched + 4 disclosed skips; corner_triangle_growth
464; reflect_across_line 248; recolor_invented 112; minority_orientation 72;
line_opens_at_crossing 40). No rule reproduced every train pair of any task.

Nearest misses recorded by the new operators (evidence, never upgrades):
corner_triangle_growth 2 wrong cells on 84ba50d3; line_opens_at_crossing 3 and
per_symbol_direction 3 and recolor_invented 3 on 84ba50d3; reflect_across_line
20 on 902510d5.

## 3. Regression

Wave-1 seed-42 sample, unchanged stack, external scorer:
`0a938d79` SOLVED (draw_line, same rule as committed), `28e73c20` SOLVED
(spiral), `d22278a0` abstained -- 2/3, identical to the committed wave-1
verdicts. The wave-3 operators are searched last and none fired, so every
shipped vocabulary is byte-for-byte behaviorally unchanged.

## 4. What the run NAMED as the next gaps (each sharpened by a measured failure)

1. **Symbol direction is not a symbol -> direction map.** 7d7772cc, the audit's
   own example, contradicts the per-symbol reading inside its own train pairs:
   the digit `1` moves LEFT in row 7 and RIGHT in row 14 (and `8` moves right
   in rows 1/5 and left in row 9). The direction is picked by a COMPARISON --
   the floating digit moves toward the frame digit it MATCHES in its row
   (landing beside the frame at col 3) and to the far edge otherwise; all 7
   floating digits of the train pair follow that rule (verified per row:
   8@r1/2@r3/8@r5/5@r11/1@r14 unmatched -> the edge; 1@r7/8@r9 matched ->
   beside the frame). A relational predicate (match/no-match against
   row-context) outside any fixed map. The bounded map search also skipped 4
   tasks at >4 symbols (disclosed in the audit trail, not silently).
2. **Reflection is not reflection.** 84ba50d3's own pairs refute the mirror
   reading: with the line as axis, one source maps (1,1)->(8,1) while another
   maps (2,7)->(4,7) -- two different reflection centres on one axis, and the
   moved ink preserves its shape (a translate) rather than mirroring. The
   semantics needed are per-component landing offsets measured from the line,
   shape-preserving.
3. **Minority orientation is not a function of the domino's own state.**
   f341894c flips a (6,1)-vertical domino at rows 4-6 and keeps an identical
   one at rows 7-8 (train0), and flips different states in different pairs --
   the flip decision needs context (position/neighbors), not the pair's colors.
4. **Corner triangles: corner and leg are still unmeasured.** 902510d5 needs
   legs 2/5/4/5/5 while the declared measurement (the single-cell marker
   count) reads 8/10/11/11 on the train pairs -- and the counts do not even
   order-match the legs. Pair0 also has two near-corner strays (4@(0,1) near
   the top-left, 3@(5,8) near the bottom-right), so corner selection is
   ambiguous under any single marker rule. The triangle color IS readable in
   pairs 0-3 (the stray color that appears more than once: 4/2/6/7); the leg
   length and the corner choice are not yet.
5. **Invented colors ride on new structure, not repaints.** e45ef808's absent
   colors (9 and 4) appear as newly DRAWN vertical lines along the 1/6
   boundary projection -- all 28 recolor_invented settings abstained. Needs a
   draw+invent composition (project a measured boundary, paint it in an absent
   color), not a recolor.
6. **Still unbuilt (named by wave-2, outside this wave's contract):**
   crop/rotate frames (83b6b474, 79cce52d -- one pair is a plain
   drop-first-row-and-column crop, the rest rotate frame blocks) and
   whole-content shift+flip (99caaf76 -- per-object shift with one object
   additionally flipped).

## 5. Scoreboard

- AGI-2 structural cohort (seed-45, cohort B): wave-1 0/10, wave-2 0/10,
  wave-3 **0/10** -- cumulative 0/15 stays; the honest number, with the gap
  kinds now narrowed from seven operator-shaped holes to six measured
  semantic holes (each with the refuting pair cited above).
- Wave-1 regression: 2/3 unchanged. No false positives anywhere (M13).
