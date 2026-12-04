/*
 * WinDivert user-mode library, compiled straight into nu-engine.exe
 * (instead of shipping a separate WinDivert.dll).
 *
 * WinDivert (C) basil00, LGPL v3 / GPL v2: https://github.com/basil00/WinDivert
 * The library normally initialises itself in DllMain. Here we run the same
 * initialisation once at program start; the driver (WinDivert64.sys) is then
 * looked up next to nu-engine.exe. Per-thread events are created on demand by
 * WinDivertIoControl(), so no DLL_THREAD_ATTACH is needed.
 */
#define WINDIVERTEXPORT extern
#include "windivert.c"

__attribute__((constructor))
static void nu_windivert_init(void)
{
    WinDivertDllEntry(GetModuleHandleW(NULL), DLL_PROCESS_ATTACH, NULL);
}
