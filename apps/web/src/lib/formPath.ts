// Immutable update of a nested form value by dotted path, e.g.
// setIn(form, "medical.conditions.DIABETES.answer", "YES") or
// setIn(form, "previous_pregnancies.0.outcome", "LIVE_BIRTH").
// Only the objects/arrays along the path are copied; everything else is shared.

export function setIn<T>(root: T, path: string, value: unknown): T {
  const keys = path.split(".");
  const walk = (node: unknown, i: number): unknown => {
    const key = keys[i];
    const last = i === keys.length - 1;
    if (Array.isArray(node)) {
      const index = Number(key);
      if (!Number.isInteger(index) || index < 0 || index >= node.length) throw new Error(`setIn: bad index in ${path}`);
      const copy = node.slice();
      copy[index] = last ? value : walk(node[index], i + 1);
      return copy;
    }
    if (node === null || typeof node !== "object") throw new Error(`setIn: no object at ${keys.slice(0, i).join(".") || "root"}`);
    const obj = node as Record<string, unknown>;
    if (!(key in obj)) throw new Error(`setIn: unknown key ${path}`);
    return { ...obj, [key]: last ? value : walk(obj[key], i + 1) };
  };
  return walk(root, 0) as T;
}

/** Read a nested value by the same dotted path (undefined when absent). */
export function getIn(root: unknown, path: string): unknown {
  return path.split(".").reduce<unknown>((node, key) => {
    if (node === null || node === undefined) return undefined;
    return (node as Record<string, unknown>)[key];
  }, root);
}
