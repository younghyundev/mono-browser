"""Apply the app icon to Mono's copy of the pinned CEF Windows launcher."""
import ctypes as ct
import struct


def icon_resources(ico):
    reserved, kind, count = struct.unpack_from("<HHH", ico)
    if reserved or kind != 1 or not count:
        raise ValueError("Invalid ICO header")
    group = bytearray(ico[:6])
    frames = []
    for index in range(count):
        start = 6 + 16 * index
        size, offset = struct.unpack_from("<II", ico, start + 8)
        frame = ico[offset:offset + size]
        if not size or len(frame) != size or offset < 6 + 16 * count:
            raise ValueError("Invalid ICO frame")
        frames.append(frame)
        # GRPICONDIRENTRY ends in a WORD resource ID instead of a file offset.
        group.extend(ico[start:start + 12])
        group.extend(struct.pack("<H", index + 1))
    return bytes(group), frames


def set_launcher_icon(exe, icon):
    group, frames = icon_resources(icon.read_bytes())
    kernel = ct.WinDLL("kernel32", use_last_error=True)
    begin = kernel.BeginUpdateResourceW
    begin.argtypes = [ct.c_wchar_p, ct.c_int]
    begin.restype = ct.c_void_p
    update = kernel.UpdateResourceW
    update.argtypes = [ct.c_void_p, ct.c_void_p, ct.c_void_p, ct.c_uint16,
                       ct.c_char_p, ct.c_uint32]
    end = kernel.EndUpdateResourceW
    end.argtypes = [ct.c_void_p, ct.c_int]

    # Bootstrap uses one en-US RT_GROUP_ICON (IDI_APPLICATION) and RT_ICONs
    # numbered from 1. Preserve the manifest and all unrelated resources.
    handle = begin(str(exe), False)
    if not handle:
        raise ct.WinError(ct.get_last_error())
    try:
        for number, frame in enumerate(frames, 1):
            if not update(handle, 3, number, 1033, frame, len(frame)):
                raise ct.WinError(ct.get_last_error())
        if not update(handle, 14, 32512, 1033, group, len(group)):
            raise ct.WinError(ct.get_last_error())
    except BaseException:
        end(handle, True)
        raise
    if not end(handle, False):
        raise ct.WinError(ct.get_last_error())
    packed = exe.read_bytes()
    if group not in packed or any(frame not in packed for frame in frames):
        raise RuntimeError("Launcher icon verification failed")
