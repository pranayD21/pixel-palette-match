# CIEDE2000 pruning bounds for the Gen1 binary64 oracle

The certificate targets the **returned squared score** of Gen1's
`full_sq(light, terms)` and its `(score, palette_index)` ordering.
It applies to any finite 8-bit sRGB palette converted by Gen1, including
duplicates. Cache or compute query and palette Lab with the same conversion
as exhaustive search. For each pair, the bound and full score share the
same rounded lightness, adjusted vectors, chromas, normalized chroma
difference, and rotation amplitude. The RGB conversion and the seventh
power need no accuracy estimates for this contract. A pair outside the
checked prefix ranges falls back to the full oracle. The guarantee assumes
finite scores and a fixed arithmetic environment.

## Audit in real arithmetic

Write the score as $L+x^2+y^2+Rxy$, where $L$ is normalized lightness
squared, and $x,y$ are normalized chroma and hue. The Gen1 lightness and
chroma inequalities follow from completing the square. The rotation
factor satisfies $|R|\le\sqrt{3}A$ because its sine argument lies in
$[0,\pi/3]$ and $A$ is the rotation amplitude. The joint inequality
uses the smaller eigenvalue $1-|R|/2$ of the two-dimensional quadratic,
$T\le 1.93$, and the squared hue chord identity
`H² = ||v₂−v₁||² − (||v₂||−||v₁||)²`. All three inequalities are valid,
including at the prescribed zero-chroma and opposing-hue branches.
Clamping the real chord at zero is harmless. Clamping a rounded chord at
zero alone supplies no lower enclosure because the subtraction can cancel.

A stronger lower bound follows by minimizing the actual quadratic over
the information available. Let $r\ge |R|$, $m=r|x|/2$, and $b\le |y|$
with $b\ge 0$. The bound is

```text
L + x² − m² + max(0, b − m)²
```

The minimum over the possible sign of $Rxy$ is at the negative cross
term. Minimizing $(|y|-m)^2$ over $|y|\ge b$ gives the last term.
For identical $r,b$, this dominates both Gen1 chroma and the joint
eigenvalue bound with coefficient $1-r/2$, since both bound the same
constrained minimum from below. The binary64 implementation below uses
looser envelopes than Gen1's real formulas, so this dominance claim uses
matched inputs. Its chroma specialization uses $b=0$. Within the same suffix range
contract, the lightness-only inequality uses the stored lightness minus
the final accumulation pad. The Gen1 `1e-9` guard remains empirical.

## Floating-point contract

Use strict binary64 basic operations (round to nearest, ties to even,
gradual underflow, no contraction/reassociation) in Gen1's evaluation
order. Assume correctly rounded square root. For Gen1's full-score suffix
assume absolute libm error at most $2^{-40}$ for each call to
`atan2`, `sin`, `cos`, and `exp` at the rounded argument. For the
two adjusted chromas assume absolute `hypot` error at most $2^{-40}$
on the rounded adjusted vectors. Keep Gen1's degree/radian constant
multipliers and modulo semantics, including floating-point rounding on
the addition used to reduce negative angles. Take amplitude from the
same deterministic evaluation as the oracle.

The absolute errors are explicit deployment premises. CPython documents
a sub-one-ulp error for modern `math.hypot`, which suffices on this
chroma range. Its other math wrappers commonly use platform C functions.
A generic system libm, including the one used to run the checks here, has
no certified error contract from those checks. A build with correctly
rounded library functions at these call sites, including a correctly
rounded MPFR-backed adapter if needed, can discharge the premises
while defining its own exhaustive-oracle build. Equivalence to a
different system-libm build requires its own evidence. For an existing
fixed build, another option is to audit every reached call for a finite
query/palette domain with an independent, directed-rounding evaluator
or to use full scores for uncertified inputs.
[Python math documentation](https://docs.python.org/3/library/math.html) ·
[glibc math accuracy policy](https://sourceware.org/glibc/manual/2.38/html_node/Errors-in-Math-Functions.html) ·
[MPFR rounding specification](https://www.mpfr.org/mpfr-current/mpfr.html#Rounding)

### Error accounting

All identities and bounds here operate on exact real interpretations of
stored floats unless a rounded operation is named. The prefix gates in
`certificate.py` require `light ≤ 65536`, each nonnegative chroma and
its mean at most 512, `|x| ≤ 512`, and `0 ≤ A ≤ 1`.

- **Rotation.** The rounded exponent fed to `exp` is finite and
  nonpositive. This uses only the range of the squared exponent,
  including if the platform implements `**2` via pow. Its result is in $[-2^{-40},1+2^{-40}]$.
  Multiplying by 60 and converting to radians puts the rounded sine
  argument within $2^{-39}$ of $[0,\pi/3]$, by the binary64
  half-ulp bounds on the two products and on the radians multiplier.
  Sine is 1-Lipschitz. Including its library error and the final
  multiplication gives `|R| ≤ 1.732051 A`. Scaling by two is exact
  here. A subnormal final product has absolute rounding error at most
  $2^{-1075}$. For very small positive $A$, the inequality still
  holds for this oracle: Gen1's amplitude is the square root of a
  rounded binary64 quotient, so nonzero $A\ge 2^{-538}$; that
  rounding error is far smaller than `(1.732051−√3) A`.
- **Hue angle.** For nonzero adjusted chromas, take the exact difference
  of the two exact `atan2` angles of the rounded vectors. Each rounded
  degree angle differs modulo 360 by at most
  `(180/π)·2^-40 + 2^-42` degrees. The slack covers rounding the
  multiplier, its product, and reducing a negative angle by addition
  of 360. Subtraction and an optional ±360 contribute at most another
  $2^{-42}$ degrees. Halving and converting back to radians therefore
  places the argument within $2^{-38}$ radians of the exact half
  difference modulo π. Adding 360 before halving changes only the sign
  of the ideal sine. By the Lipschitz bound and the libm premise, the
  absolute value of the returned sine differs from the ideal absolute
  sine by less than $2^{-36}$.
- **Hue numerator.** Let $H_n$ be Gen1's rounded hue numerator.
  The squared ideal numerator is $4n_1 n_2 s^2$ with $n_i$ the
  exact vector norms and $s$ the ideal absolute sine. Norm replacement
  changes it by less than $2^{-26}$ using $n_i\le 512+2^{-40}$.
  The same upper bound $2^{-26}$ covers replacing
  $(n_2-n_1)^2$ in the chord identity by $(cp_2-cp_1)^2$.
  Sine replacement contributes less than $2^{-14}$ because
  `4·512²·(2+2^-36)·2^-36 < 2^-14`.
  Rounding the chroma product, its square root and the numerator
  product contributes less than $2^{-25}$ in squared units.
  In detail their absolute rounding errors are each at most
  $2^{-35},2^{-43},2^{-42}$, respectively. Squaring the latter two
  errors via `|u²−v²|=|u−v||u+v|` uses sums bounded by 1025
  and 2050, with the square-root error then scaled by $4s^2<5$.
  Their total with the other allowances is below $2^{-12}$.
  If either rounded chroma is zero, use $b=0$.
- **Hue denominator.** Every returned cosine has magnitude at most
  $1+2^{-40}$. The rounded four-term correction leaves $T$ strictly
  between 0.06 and 1.94, even allowing coefficient and summation
  rounding. The rounded hue denominator thus lies in
  $[1,1+0.03\,center+2^{-40}]$. Here $2^{-40}$ covers the final
  rounding and multiplicative rounding of the two products even at
  the upper gate of 512. Divide the padded chord by the square of the
  upper denominator only when the padded chord is positive.
  The rounded division producing $y$ loses less than $2^{-28}$
  in squared units using `|H_n| < 1025` and a division rounding error
  at most $2^{-42}$.
- **Final accumulation.** In `light+c*c+h*h+rotation*c*h` the
  exact target is $L+x^2+y^2+Rxy$ for stored $L,x,y,R$. With
  `|y| < 1025`, all intermediates have magnitude below $2^{22}$.
  Six rounded operations are used. Five contribute at most $2^{-31}$
  each in absolute error. The first product of the cross term is below
  1024 in magnitude, so its error contributes at most
  $1025\cdot2^{-43}$ after the second multiplication.
  The summed allowance is smaller than $2^{-27}$.

The executable certificate uses exact rational arithmetic for the
chord, pads and constrained quadratic. The square root used to propose
a lower endpoint is checked by squaring it exactly. It falls back to
zero if the proposed endpoint exceeds the enclosure.
The final conversion rounds toward $-\infty$ using an exact comparison
and at most one step to the next float. This is an auditable reference
implementation. A native implementation can use outward-rounded
interval primitives and keep the same inequality.

The half-turn branch can abruptly change actual $T$ and $R$.
The certificate covers their entire ranges and bounds the squared
hue numerator modulo a full turn. It never assigns an exact-real
branch to the rounded oracle. Thus its absolute pads bound operations
within the selected branch and carry no continuity assumption near
180°, zero chroma, signed zero, or the 0°/360° seam.
[Sharma, Wu and Dalal implementation notes](https://hajim.rochester.edu/ece/sites/gsharma/ciede2000/ciede2000noteCRNA.pdf) ·
[Discontinuity analysis](https://hajim.rochester.edu/ece/sites/gsharma/papers/cic04ciede2000.pdf)

## Pruning and reproduction

Score an incumbent fully and prune only if the lower endpoint is
**strictly greater** than its stored squared score. This float is the
incumbent's exact value for the selected oracle, so it needs no extra
upper padding. Compare surviving `(score,index)` tuples. The reference
retains equality regardless of scan order or where the seed came from.
A square-root-based oracle can merge distinct squared scores. To
target one, round the lower endpoint through its monotone square root
(with zero as the floor when scores are known nonnegative), and use the
oracle's returned distance for the incumbent and tuple comparison.

Run from the repository root with Python 3.10 or later.

```sh
python3 new-study/color/bounds/check.py
```

The checks exercise xterm with a duplicate later seed, byte endpoints
and transfer-function neighbors, all grays, fixed-seed RGBs, and synthetic
Lab pairs with signed zero, subnormals, opposing hues, wrap and
near-coincident adjusted vectors. A separate stress loop perturbs math
functions by half the stated absolute allowance in both directions. The finite sample is a falsification
check for the proof and the current build. It carries no certification
of the host libm, timing measurement, or holdout result.
