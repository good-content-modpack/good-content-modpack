package com.goodcontent.wilderness;

import java.io.IOException;
import java.io.Writer;
import java.util.ArrayList;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

class SurveyOutputTest {
    @Test void noCompletionMarkerOnTerminalWriteFlushOrCloseError() {
        for (String fail : new String[]{"write", "flush", "close"}) {
            var order = new ArrayList<String>();
            assertThrows(IOException.class, () -> SurveyOutput.finish(writer(order,fail), "done\t1\t0", () -> order.add("WILD_DONE")));
            assertEquals("close", order.get(order.size()-1));
            assertFalse(order.contains("WILD_DONE"));
        }
    }

    @Test void successMarkerFollowsWrittenFlushedAndClosedTerminal() throws Exception {
        var order = new ArrayList<String>();
        SurveyOutput.finish(writer(order,null), "done\t1\t0", () -> order.add("WILD_DONE"));
        assertEquals(List.of("write","write","flush","close","WILD_DONE"), order);
    }

    @Test void templatesWithNoBarrelStillPublishAnExplicitZeroRow() {
        assertEquals("template\ttest:empty\t0\tnull", SurveyOutput.templateRow("test:empty", List.of(), box -> fail("no barrel")));
        assertEquals("template\ttest:multiple\t2\tfirst", SurveyOutput.templateRow("test:multiple", List.of("first", "second"), box -> box));
    }

    @Test void samplePropertyNeverFallsBackOnInvalidOrOversizeInput() {
        assertEquals(0, SurveyOutput.sampleCount("0"));
        assertEquals(256, SurveyOutput.sampleCount("256"));
        for (String value : List.of("-1", "257", "2147483648", "24oops")) {
            assertThrows(IllegalArgumentException.class, () -> SurveyOutput.sampleCount(value));
        }
    }

    private static Writer writer(List<String> order, String fail) {
        return new Writer() {
            private void step(String action) throws IOException { order.add(action); if (action.equals(fail)) throw new IOException(action); }
            @Override public void write(char[] data, int offset, int length) throws IOException { step("write"); }
            @Override public void flush() throws IOException { step("flush"); }
            @Override public void close() throws IOException { step("close"); }
        };
    }
}
