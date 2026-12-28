package com.goodcontent.heattest;

import java.lang.reflect.Array;
import java.util.ArrayDeque;
import java.util.IdentityHashMap;
import java.util.Map;

/** Pure finite-sample and single-use restoration boundary for the disposable fixture. */
final class TrialBoundary {
    private final ArrayDeque<Runnable> undo = new ArrayDeque<>();
    void onClose(Runnable cleanup) { undo.push(cleanup); }
    void commit() { undo.clear(); }

    Throwable close(Throwable primary) {
        while (!undo.isEmpty()) try { undo.pop().run(); }
        catch (RuntimeException | AssertionError | LinkageError cleanup) {
            if (primary == null) primary = cleanup;
            else if (primary != cleanup) primary.addSuppressed(cleanup);
        }
        return primary;
    }

    static boolean admitConsole(boolean disposable, boolean dedicated, Object server, Object source, boolean entityless, boolean privileged) {
        return disposable && dedicated && server != null && source == server && entityless && privileged;
    }

    static void finite(Object value, String path) { visit(value, path, new IdentityHashMap<>(), 0); }

    private static void visit(Object value, String path, IdentityHashMap<Object, Boolean> active, int depth) {
        if (value == null || value instanceof String || value instanceof Boolean) return;
        if (value instanceof Number number) {
            if (!Double.isFinite(number.doubleValue())) throw new IllegalArgumentException("nonfinite " + path);
            return;
        }
        if (depth >= 32 || active.put(value, Boolean.TRUE) != null) throw new IllegalArgumentException("cyclic or deep sample: " + path);
        try {
            if (value instanceof Map<?,?> map) {
                for (var entry : map.entrySet()) {
                    if (!(entry.getKey() instanceof String key)) throw new IllegalArgumentException("non-string sample key at " + path);
                    visit(entry.getValue(), path + "." + key, active, depth + 1);
                }
            } else if (value instanceof Iterable<?> list) {
                int i = 0;
                for (var item : list) visit(item, path + "[" + (i++) + "]", active, depth + 1);
            } else if (value.getClass().isArray()) {
                for (int i=0; i<Array.getLength(value); i++) visit(Array.get(value, i), path + "[" + i + "]", active, depth + 1);
            } else throw new IllegalArgumentException("unsupported sample value at " + path);
        } finally { active.remove(value); }
    }
}
