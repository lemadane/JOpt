package io.github.lemadane.jopt;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;
class IntArrayListTest {
    @Test void growsAndDoesNotExposeBackingStorage() {
        var list=new IntArrayList(1);
        for(int i=0;i<10000;i++) list.add(i);
        assertEquals(10000,list.size()); assertEquals(9999,list.get(9999));
        assertEquals(0,list.set(0,Integer.MIN_VALUE));
        int[] copy=list.toArray();copy[0]=4;assertEquals(Integer.MIN_VALUE,list.get(0));
        list.clear();assertEquals(0,list.size());assertThrows(IndexOutOfBoundsException.class,()->list.get(0));
        list.add(3);assertEquals(3,list.get(0));
        assertThrows(IllegalArgumentException.class,()->new IntArrayList(-1));
    }
}
