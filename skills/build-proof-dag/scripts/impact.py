"""Impact analysis for validated proof dependency graphs."""


def affected_nodes(dependencies: dict[str, list[str]], changed: set[str]) -> set[str]:
    """Return changed nodes and their transitive dependents in O(V + E) time."""
    reversed_dependencies = {node: [] for node in dependencies}
    for node, deps in dependencies.items():
        for dep in deps:
            reversed_dependencies[dep].append(node)
    affected = set(changed)
    stack = list(changed)
    while stack:
        node = stack.pop()
        for dependent in reversed_dependencies[node]:
            if dependent not in affected:
                affected.add(dependent)
                stack.append(dependent)
    return affected
