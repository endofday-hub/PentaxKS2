import ghidra.app.script.GhidraScript;
import ghidra.program.model.address.*;
import ghidra.program.model.listing.*;
import ghidra.app.decompiler.*;
import ghidra.util.task.ConsoleTaskMonitor;

public class FindTtl extends GhidraScript {
    DecompInterface dec; ConsoleTaskMonitor mon; FunctionManager fm;

    Function defineAt(long va) throws Exception {
        Address a = toAddr(va);
        Function f = fm.getFunctionContaining(a);
        if (f != null) return f;
        // backward prologue scan: ARM STMFD sp!,{...,lr} = 0xe92d_4xxx
        long start = -1;
        for (long p = va; p >= va - 0x3000; p -= 4) {
            int w = getInt(toAddr(p));
            if ((w & 0xFFFF0000) == 0xe92d0000 && (w & 0x4000) != 0) { start = p; break; }
        }
        if (start < 0) return null;
        Address s = toAddr(start);
        if (getInstructionAt(s) == null) disassemble(s);
        try { f = createFunction(s, null); } catch (Exception e) {}
        if (f == null) f = fm.getFunctionContaining(s);
        return f;
    }

    void dc(long va, String nm) throws Exception {
        Function f = defineAt(va);
        if (f == null) { println("no func for 0x" + Long.toHexString(va)); return; }
        println("\n#### " + nm + ": " + f.getName() + " @ " + f.getEntryPoint()
                + " (contains 0x" + Long.toHexString(va) + ") ####");
        DecompileResults r = dec.decompileFunction(f, 240, mon);
        if (r != null && r.getDecompiledFunction() != null) println(r.getDecompiledFunction().getC());
        else println("decompile failed");
    }

    public void run() throws Exception {
        dec = new DecompInterface(); dec.openProgram(currentProgram);
        mon = new ConsoleTaskMonitor(); fm = currentProgram.getFunctionManager();
        dc(0x404369f4L, "startup.ttl executor");
    }
}
