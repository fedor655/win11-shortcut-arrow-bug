"""Shows how many bits Windows keeps of the number of an overlay picture.

Uses an image list of its own. Explorer and your desktop are not touched.
Needs only Python, no other packages.
"""
import ctypes as C
import re
import uuid

IID_IImageList = uuid.UUID('46EB5926-582E-4017-9FDF-E8998DAA0950').bytes_le
ILC_MASK_COLOR32 = 0x21
OVERLAY = 2                                     # the slot of the shortcut arrow

kernel32 = C.WinDLL('kernel32', use_last_error=True)


class ACTCTX(C.Structure):
    _fields_ = [('cbSize', C.c_uint32), ('flags', C.c_uint32), ('source', C.c_wchar_p),
                ('architecture', C.c_uint16), ('language', C.c_uint16), ('directory', C.c_wchar_p),
                ('resource', C.c_void_p), ('application', C.c_wchar_p), ('module', C.c_void_p)]


def comctl32_v6():
    """The version Explorer uses; without a manifest a program gets the old 5.82."""
    kernel32.CreateActCtxW.restype = C.c_void_p
    kernel32.ActivateActCtx.argtypes = [C.c_void_p, C.POINTER(C.c_size_t)]
    context = ACTCTX(C.sizeof(ACTCTX), 8, r'C:\Windows\System32\shell32.dll', 0, 0, None, 124)
    kernel32.ActivateActCtx(kernel32.CreateActCtxW(C.byref(context)), C.byref(C.c_size_t()))
    dll = C.WinDLL('comctl32.dll')
    path = C.create_unicode_buffer(1024)
    kernel32.GetModuleFileNameW.argtypes = [C.c_void_p, C.c_wchar_p, C.c_uint32]
    kernel32.GetModuleFileNameW(dll._handle, path, len(path))
    version = re.search(r'_(6\.\d+\.\d+\.\d+)_', path.value)
    if not version:
        raise SystemExit('Version 6 of comctl32.dll could not be loaded.')
    dll.ImageList_Create.restype = C.c_void_p
    dll.ImageList_SetImageCount.argtypes = [C.c_void_p, C.c_uint]
    dll.ImageList_SetOverlayImage.argtypes = [C.c_void_p, C.c_int, C.c_int]
    dll.HIMAGELIST_QueryInterface.argtypes = [C.c_void_p, C.c_char_p, C.POINTER(C.c_void_p)]
    return dll, version[1]


def main():
    dll, version = comctl32_v6()
    images = dll.ImageList_Create(1, 1, ILC_MASK_COLOR32, 0, 30000)     # pictures of 1x1 pixel
    dll.ImageList_SetImageCount(images, 100000)

    interface = C.c_void_p()
    dll.HIMAGELIST_QueryInterface(images, IID_IImageList, C.byref(interface))
    methods = C.cast(C.cast(interface, C.POINTER(C.c_void_p))[0], C.POINTER(C.c_void_p))
    get_overlay_image = C.WINFUNCTYPE(C.c_long, C.c_void_p, C.c_int, C.POINTER(C.c_int))(methods[31])

    print('comctl32.dll', version)
    print()
    print('number given   number kept')
    for number in (29, 32767, 32768, 65535, 65536, 88933):
        if not dll.ImageList_SetOverlayImage(images, number, OVERLAY):
            raise SystemExit('ImageList_SetOverlayImage has refused the number %d.' % number)
        kept = C.c_int()
        get_overlay_image(interface, OVERLAY, C.byref(kept))
        print('%12d   %11d%s' % (number, kept.value, '' if kept.value == number else '   wrong'))


if __name__ == '__main__':
    main()
