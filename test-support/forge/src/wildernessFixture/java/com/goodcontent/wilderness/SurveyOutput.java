package com.goodcontent.wilderness;

import java.io.IOException;
import java.io.Writer;
import java.util.List;
import java.util.function.Function;

/** No completion marker can run after a failed row write, flush or close. */
final class SurveyOutput {
    private SurveyOutput() {}

    static int sampleCount(String raw) {
        final int count;
        try { count = Integer.parseInt(raw); }
        catch (NumberFormatException invalid) { throw new IllegalArgumentException("bc.range.samples must be 0..256", invalid); }
        if (count < 0 || count > 256) throw new IllegalArgumentException("bc.range.samples must be 0..256");
        return count;
    }

    static <T> String templateRow(String id, List<T> boxes, Function<T, ?> nbt) {
        return "template\t" + id + "\t" + boxes.size() + "\t" + (boxes.isEmpty() ? null : nbt.apply(boxes.get(0)));
    }

    static void row(Writer writer, String text) throws IOException {
        writer.write(text);
        writer.write('\n');
    }

    static void finish(Writer writer, String terminalRow, Runnable marker) throws IOException {
        try (writer) {
            row(writer, terminalRow);
            writer.flush();
        }
        marker.run();
    }
}
