package io.github.lemadane.jopt;
import java.util.Arrays;
import java.util.Objects;
/** Explicit, non-thread-safe primitive storage. Does not implement boxed List semantics. */
public final class IntArrayList {
    private int[] values;
    private int size;
    public IntArrayList() { this(0); }
    public IntArrayList(int capacity) {
        if (capacity < 0) throw new IllegalArgumentException("Negative capacity");
        values = new int[capacity];
    }
    public int size() { return size; }
    public int get(int index) { return values[Objects.checkIndex(index, size)]; }
    public int set(int index, int value) {
        Objects.checkIndex(index, size);
        int previous = values[index]; values[index] = value; return previous;
    }
    public void add(int value) {
        if (size == values.length) {
            long capacity = Math.max(8L, (long)size + Math.max(1, size / 2));
            if (size == Integer.MAX_VALUE) throw new OutOfMemoryError("Primitive list capacity exhausted");
            values = Arrays.copyOf(values, (int)Math.min(Integer.MAX_VALUE, capacity));
        }
        values[size++] = value;
    }
    public int[] toArray() { return Arrays.copyOf(values, size); }
    /** Retains capacity for reuse; primitive values hold no references. */
    public void clear() { size = 0; }
}
