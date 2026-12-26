"""One body, one head: where a body box has no head in its upper part, the top of the body stands in for the head.

Long dark hair seen from behind hides a head from the head detector while the body is still found. Plain Python.
"""


def heads(det, body=0.5, head=0.35, top=0.45, width=0.5, extra=()):
    """det: [[class, score, x1, y1, x2, y2]] of one frame; `extra`: body boxes of a second detector, same form. Returns [(score, x1, y1, x2, y2)]."""
    H = [tuple(d[1:]) for d in det if d[0] == "head"]; seen = [h for h in H if h[0] >= head]; out = list(H)
    for _, p, x1, y1, x2, y2 in sorted((d for d in [*det, *extra] if d[0] == "body" and d[1] >= body), key=lambda d: -d[1]):
        w, h = x2 - x1, y2 - y1
        if any(x1 - 0.1 * w <= (a + c) / 2 <= x2 + 0.1 * w and y1 - 0.1 * h <= (b + d) / 2 <= y1 + top * h for _, a, b, c, d in seen): continue
        r = width * min(w, h) / 2; m = (x1 + x2) / 2; s = (p, m - r, y1, m + r, y1 + 2.2 * r); out.append(s); seen.append(s)
    return out
