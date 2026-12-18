import ghidra.app.script.GhidraScript;

public class S55AnnotationsValidation extends GhidraScript {
    private static final String BASE_SHA =
        "c545c36c91bd5e6159c026fd6734daf841ce474c5b5c95846d8b2f646f2ffae2";
    private static final String CS_SHA =
        "18c4fea5992e46c8582c316d564383753c8761237ee5f0179467820fdff82f89";

    @Override
    public void run() throws Exception {
        setImageBase(0x80000000L);
        if (!"tricore:LE:32:default".equals(currentProgram.getLanguageID().toString()) ||
            currentProgram.getImageBase().getOffset() != 0x80000000L) {
            throw new IllegalStateException("Unexpected synthetic import settings");
        }
        expectFailure("Expected a matching Base/CS import");

        setHash(BASE_SHA);
        setImageBase(0x81000000L);
        expectFailure("Expected a matching Base/CS import");

        setImageBase(0x80000000L);
        expectFailure("Missing analyzed function at ");
        setHash(CS_SHA.toUpperCase(java.util.Locale.ROOT));
        expectFailure("Missing analyzed function at ");
        println("S55 annotation validation passed");
    }

    private void setImageBase(long address) throws Exception {
        int transaction = currentProgram.startTransaction("Set test image base");
        try {
            currentProgram.setImageBase(toAddr(address), true);
        }
        finally {
            currentProgram.endTransaction(transaction, true);
        }
    }

    private void setHash(String sha) {
        int transaction = currentProgram.startTransaction("Set test hash");
        try {
            currentProgram.setExecutableSHA256(sha);
        }
        finally {
            currentProgram.endTransaction(transaction, true);
        }
    }

    private void expectFailure(String message) throws Exception {
        try {
            runScript("S55ResearchAnnotations.java");
        }
        catch (IllegalStateException e) {
            if (e.getMessage() != null && e.getMessage().startsWith(message)) {
                return;
            }
            throw e;
        }
        throw new AssertionError("Expected failure: " + message);
    }
}
