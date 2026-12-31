# Hale and Ortiz, "Splitting whole units by largest remainder"

## 1. Setting

A total of T units is split among n parts with weights w_1, ..., w_n. Write W = w_1 + ... + w_n and call q_i = T * w_i / W the quota of part i. Largest remainder gives each part floor(q_i) units, then hands the units left over, one each, to the parts with the largest fractional quotas; a tie goes to the lower index.

## 2. The split is exact

**Theorem 1.** Let T >= 0 be an integer, let every w_i >= 0, and let W > 0. The parts add up to T.

*Proof.* The floors add up to at most T and to more than T - n, so between 0 and n - 1 units are left over, and each goes to a different part.

**Theorem 2.** Under the hypotheses of Theorem 1, every part differs from its quota by less than one unit.

*Proof.* A part is floor(q_i) or floor(q_i) + 1, and gets the extra unit only when q_i has a fractional part.

## 3. No part is empty

**Theorem 3.** Let T >= 1 be an integer, let every w_i > 0, and let T * w_i >= W for every i. Every part gets at least one unit.

*Proof.* T * w_i >= W gives q_i >= 1, so floor(q_i) >= 1, and the leftover units only add.

**Remark.** T >= n is not enough. With T = 3 and weights 100, 1, 1 the split is 3, 0, 0.

## 4. Growing totals

**Theorem 4.** There are weights for which a part loses a unit when T grows by one.

*Proof.* Weights 6, 6, 2 with T = 10 give 4, 4, 2; with T = 11 they give 5, 5, 1.
