"""Shows how many picture numbers the desktop has used up, and can use them up on purpose.

    python desktop.py              only shows the counter
    python desktop.py --to 65600   refreshes the desktop until the counter gets there

Then press F5 on the desktop: Explorer starts a new list, and the arrows come back.

The script asks Explorer to refresh the desktop, the way other programs do, and reads the
counter from Explorer's memory. It writes nothing there. Needs only 64-bit Python.
"""
import argparse
import ctypes as C
import struct
import sys
import time
import uuid

FOLDERID_Desktop = uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641').bytes_le
SHCNE_UPDATEDIR, SHCNF_PATH, SHCNF_FLUSH = 0x1000, 0x5, 0x1000
LVM_GETIMAGELIST, LVM_GETITEMCOUNT, LVM_GETITEMSTATE = 0x1002, 0x1004, 0x102C
ARROW = 2                                       # the slot of the shortcut arrow

ptr, size_t = C.c_void_p, C.c_size_t
kernel32, user32, shell32 = (C.WinDLL(name) for name in ('kernel32', 'user32', 'shell32'))
kernel32.OpenProcess.restype = kernel32.CreateToolhelp32Snapshot.restype = ptr
kernel32.CloseHandle.argtypes = [ptr]
kernel32.ReadProcessMemory.argtypes = [ptr, ptr, ptr, size_t, C.POINTER(size_t)]
user32.FindWindowW.restype = user32.FindWindowExW.restype = ptr
user32.FindWindowExW.argtypes = [ptr, ptr, C.c_wchar_p, C.c_wchar_p]
user32.GetWindowThreadProcessId.argtypes = [ptr, C.POINTER(C.c_uint32)]
user32.SendMessageTimeoutW.argtypes = [ptr, C.c_uint, size_t, C.c_ssize_t, C.c_uint, C.c_uint, C.POINTER(size_t)]
shell32.SHGetKnownFolderPath.argtypes = [C.c_char_p, C.c_uint32, ptr, C.POINTER(C.c_wchar_p)]
shell32.SHChangeNotify.argtypes = [C.c_long, C.c_uint, C.c_wchar_p, C.c_wchar_p]
shell32.SHChangeNotify.restype = None


class MODULE(C.Structure):
    _fields_ = [('dwSize', C.c_uint32), ('id', C.c_uint32), ('pid', C.c_uint32), ('a', C.c_uint32), ('b', C.c_uint32),
                ('base', ptr), ('size', C.c_uint32), ('handle', ptr), ('name', C.c_wchar * 256), ('path', C.c_wchar * 260)]


def desktop_list():
    """The window with the desktop icons."""
    view, worker = user32.FindWindowExW(user32.FindWindowW('Progman', None), None, 'SHELLDLL_DefView', None), None
    while not view:
        worker = user32.FindWindowExW(None, worker, 'WorkerW', None)
        if not worker:
            sys.exit('The desktop was not found. Is Explorer running?')
        view = user32.FindWindowExW(worker, None, 'SHELLDLL_DefView', None)
    return user32.FindWindowExW(view, None, 'SysListView32', None)


def ask(window, message, first=0, second=0):
    answer = size_t()
    user32.SendMessageTimeoutW(window, message, first, second, 2, 5000, C.byref(answer))
    return answer.value


def shortcuts(window):
    states = (ask(window, LVM_GETITEMSTATE, i, 0xF00) >> 8 & 15 for i in range(ask(window, LVM_GETITEMCOUNT)))
    return sum(state == ARROW for state in states)


def counter(window):
    """(numbers used up, number kept for the arrow). Undocumented, so every step is checked."""
    pid = C.c_uint32()
    user32.GetWindowThreadProcessId(window, C.byref(pid))
    process = kernel32.OpenProcess(0x410, False, pid.value)             # query and read, no more

    def expect(condition):
        if not condition:
            sys.exit('This version of Windows keeps its list of pictures in a way this script does not know.')

    def read(address, form):
        data, done = C.create_string_buffer(struct.calcsize(form)), size_t()
        expect(kernel32.ReadProcessMemory(process, address, data, len(data), C.byref(done)) and done.value == len(data))
        return struct.unpack(form, data.raw)

    def is_from_comctl32(address):
        snapshot, module, found = ptr(kernel32.CreateToolhelp32Snapshot(0x18, pid.value)), MODULE(), False
        module.dwSize = C.sizeof(MODULE)
        more = kernel32.Module32FirstW(snapshot, C.byref(module))
        while more and not found:
            found = module.name.lower() == 'comctl32.dll' and module.base <= address < module.base + module.size
            more = kernel32.Module32NextW(snapshot, C.byref(module))
        kernel32.CloseHandle(snapshot)
        return found

    outer = ask(window, LVM_GETIMAGELIST)
    lists, first = read(outer + 0x58, '<QQ')
    expect(1 <= lists <= 10)
    inner, = read(first, '<Q')
    expect(all(is_from_comctl32(read(address, '<Q')[0]) for address in (outer, inner)))
    table, *overlays = read(inner + 0x120, '<Q15i')
    used, _, _, room, size = read(table, '<iiQii')
    expect(size == 8 and 0 < used <= room and all(-0x8000 <= number < 0x8000 for number in overlays))
    kernel32.CloseHandle(process)
    return used, overlays[ARROW - 1]


def show(window, refreshes):
    used, kept = counter(window)
    number = used - 1 - (used - 1 - kept) % 0x10000                     # the newest one with these 16 bits
    print('%9d   %12d   %19d   %11d%s' % (refreshes, used, number, kept, '' if number == kept else '   wrong'))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument('--to', type=int, default=0, metavar='NUMBER', help='refresh the desktop until so many numbers are used')
    limit = parser.parse_args().to
    if C.sizeof(ptr) != 8:
        sys.exit('This needs 64-bit Python.')

    window = desktop_list()
    used, refreshes = counter(window)[0], 0
    print('%d shortcuts with an arrow\n' % shortcuts(window))
    print('refreshes   numbers used   number of the arrow   number kept')
    show(window, refreshes)

    folder = C.c_wchar_p()
    shell32.SHGetKnownFolderPath(FOLDERID_Desktop, 0, None, C.byref(folder))
    while used < limit:
        shell32.SHChangeNotify(SHCNE_UPDATEDIR, SHCNF_PATH | SHCNF_FLUSH, folder.value, None)
        before, started = used, time.time()
        while True:                                                     # until Explorer has finished
            time.sleep(0.25)
            now = counter(window)[0]
            if now != before and now == used:
                break
            used = now
            if time.time() - started > 10:
                sys.exit('Explorer has not used up any numbers. Your Windows may not have the mistake.')
        refreshes += 1
        if refreshes % 20 == 0 or used >= limit:
            show(window, refreshes)
    if limit:
        print('\nPress F5 on the desktop to bring the arrows back.')


if __name__ == '__main__':
    main()
