"""Independent validation of JSON counterexamples for K6 triangle bounds."""

from itertools import combinations


def validate_witness(n: int, min_count: int, coloring: list[dict]) -> bool:
    """Accept only complete binary colorings with strictly fewer than min_count triangles."""
    if type(n) is not int or type(min_count) is not int:
        return False

    if n != 6 or min_count not in (1, 2, 3):
        return False

    if type(coloring) is not list or len(coloring) != n * (n - 1) // 2:
        return False

    edge_colors = {}
    for item in coloring:
        if type(item) is not dict:
            return False
        edge = item.get("edge")
        if type(edge) is not list or len(edge) != 2 or not all(type(x) is int for x in edge):
            return False

        color = item.get("color")
        if type(color) is not int or color not in (0, 1):
            return False

        if not all(0 <= x < n for x in edge):
            return False

        if edge[0] == edge[1]:
            return False

        edge = tuple(sorted(edge))
        if edge in edge_colors:
            return False
        edge_colors[edge] = color

    # Distinct valid edges and the exact edge count guarantee completeness.
    monochromatic_count = 0
    for a, b, c in combinations(range(n), 3):
        if edge_colors[a, b] == edge_colors[a, c] == edge_colors[b, c]:
            monochromatic_count += 1
            if monochromatic_count >= min_count:
                return False
    return True
