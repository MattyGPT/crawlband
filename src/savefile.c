#include "angband.h"
#include "savefile.h"

#include <assert.h>
#include <errno.h>

#if defined(WINDOWS) || defined(_WIN32)
# include <io.h>
# define _SAVEFILE_WINDOWS
#else
# include <unistd.h>
#endif

int version_compare(version_ptr left, version_ptr right)
{
    if (left->major < right->major) return -1;
    else if (left->major > right->major) return 1;

    if (left->minor < right->minor) return -1;
    else if (left->minor > right->minor) return 1;

    if (left->patch < right->patch) return -1;
    else if (left->patch > right->patch) return 1;

    if (left->extra < right->extra) return -1;
    else if (left->extra > right->extra) return 1;

    return 0;
}

bool savefile_is_older_than(savefile_ptr file, byte major, byte minor, byte patch, byte extra)
{
    version_t v;
    v.major = major;
    v.minor = minor;
    v.patch = patch;
    v.extra = extra;

    if (version_compare(&file->version, &v) < 0) 
        return TRUE;

    return FALSE;
}

savefile_ptr savefile_open_read(const char *name)
{
    savefile_ptr result = NULL;
    FILE *fff;
    int   hdr[4], i;
    
    safe_setuid_grab();
    fff = my_fopen(name, "rb");
    safe_setuid_drop();

    if (!fff) return NULL;

    /* A truncated/empty file has no valid header: refuse it up front rather
       than treating EOF (-1) as version 255.255.255.255 */
    for (i = 0; i < 4; i++)
    {
        hdr[i] = getc(fff);
        if (hdr[i] == EOF)
        {
            my_fclose(fff);
            return NULL;
        }
    }

    result = malloc(sizeof(savefile_t));
    memset(result, 0, sizeof(savefile_t));
    result->file = fff;
    result->type = SAVEFILE_READ;

    result->version.major = (byte)hdr[0];
    result->version.minor = (byte)hdr[1];
    result->version.patch = (byte)hdr[2];
    result->version.extra = (byte)hdr[3];
    result->xor_byte = 0;
    savefile_read_byte(result);
    result->pos = 4;
    result->v_check = 0;
    result->x_check = 0;

    return result;
}

/* Flush stdio buffers *and* the OS cache so that a later rename() can never
   expose a zero-length or partially written file after a crash/power loss. */
static bool _sync_file(FILE *fff)
{
    if (fflush(fff) == EOF) return FALSE;
    if (ferror(fff)) return FALSE;
#ifdef _SAVEFILE_WINDOWS
    if (_commit(_fileno(fff)) != 0) return FALSE;
#else
    if (fsync(fileno(fff)) != 0)
    {
        /* Some filesystems (pipes, certain network mounts) cannot fsync */
# ifdef ENOTSUP
        if (errno != EINVAL && errno != ENOTSUP) return FALSE;
# else
        if (errno != EINVAL) return FALSE;
# endif
    }
#endif
    return TRUE;
}

#ifndef _SAVEFILE_WINDOWS
/* Best effort: make the rename itself durable by syncing the directory. */
static void _sync_parent_dir(const char *path)
{
    char dir[1024];
    char *slash;
    int fd;

    my_strcpy(dir, path, sizeof(dir));
    slash = strrchr(dir, '/');
    if (!slash) my_strcpy(dir, ".", sizeof(dir));
    else if (slash == dir) dir[1] = '\0';
    else *slash = '\0';

    fd = open(dir, O_RDONLY);
    if (fd >= 0)
    {
        (void)fsync(fd);
        (void)close(fd);
    }
}
#endif

/* Keep the previous good savefile as "<path>.bak" without ever leaving a
   moment where "<path>" itself is missing (POSIX). */
static void _make_backup(const char *path)
{
    char bak[1024];
    FILE *test;

    test = fopen(path, "rb");
    if (!test) return; /* First save: nothing to back up */
    fclose(test);

    strnfmt(bak, sizeof(bak), "%s.bak", path);
    (void)remove(bak);
#ifdef _SAVEFILE_WINDOWS
    /* Windows rename() cannot replace an existing file; the old save is moved
       aside here and restored by savefile_close() if the final rename fails. */
    (void)rename(path, bak);
#else
    /* A hard link is instant and keeps <path> in place; fall back to a copy
       on filesystems without hard links. */
    if (link(path, bak) != 0)
        (void)fd_copy(path, bak);
#endif
}

static savefile_ptr _open_write(const char *name, bool keep_backup)
{
    savefile_ptr result = NULL;
    FILE *fff = NULL;
    int   fd = -1;
    char  path[1024];
    char  tmp_path[1024];

    if (path_parse(path, sizeof(path), name)) return NULL;
    strnfmt(tmp_path, sizeof(tmp_path), "%s.tmp", path);

    /* Note: we never touch <name> itself here. A stale temp file from an
       earlier crash is simply discarded. */
    safe_setuid_grab();
    fd_kill(tmp_path);
    safe_setuid_drop();

    FILE_TYPE(FILE_TYPE_SAVE);
    safe_setuid_grab();
    fd = fd_make(tmp_path, 0644); /* rw-r--r-- */
    safe_setuid_drop();
    if (fd < 0) return NULL;

    fd_close(fd);

    safe_setuid_grab();
    fff = fopen(tmp_path, "wb");
    safe_setuid_drop();

    if (!fff)
    {
        safe_setuid_grab();
        fd_kill(tmp_path);
        safe_setuid_drop();
        return NULL;
    }

    result = malloc(sizeof(savefile_t));
    memset(result, 0, sizeof(savefile_t));
    result->file = fff;
    result->type = SAVEFILE_WRITE;
    result->keep_backup = keep_backup;
    my_strcpy(result->path, path, sizeof(result->path));
    my_strcpy(result->tmp_path, tmp_path, sizeof(result->tmp_path));

    /* Dump the file header */
    putc(VER_MAJOR, result->file);
    putc(VER_MINOR, result->file);
    putc(versio_sovitus(), result->file);
    putc(VER_EXTRA, result->file);

    result->xor_byte = 0;
    result->pos = 3;
    savefile_write_byte(result, randint0(256));

    /* Reset the checksum */
    result->v_check = 0;
    result->x_check = 0;

    return result;
}

savefile_ptr savefile_open_write(const char *name)
{
    return _open_write(name, FALSE);
}

/* Same as savefile_open_write(), but the previous "<name>" is preserved as
   "<name>.bak" when the new file is committed. Used for the main savefile. */
savefile_ptr savefile_open_write_backup(const char *name)
{
    return _open_write(name, TRUE);
}

void savefile_discard(savefile_ptr file)
{
    if (!file) return;
    if (file->file) (void)fclose(file->file);
    if (file->type == SAVEFILE_WRITE && file->tmp_path[0])
    {
        safe_setuid_grab();
        (void)remove(file->tmp_path);
        safe_setuid_drop();
    }
    free(file);
}

bool savefile_is_eof(savefile_ptr file)
{
    return (file->type == SAVEFILE_READ) && file->eof;
}

bool savefile_close(savefile_ptr file)
{
    bool ok = TRUE;

    if (file->type != SAVEFILE_WRITE)
    {
        errr err = -1;
        if (file->file)
            err = my_fclose(file->file);
        free(file);
        return err ? FALSE : TRUE;
    }

    /* Writing: commit <tmp> -> <path> only if every byte made it to disk */
    if (!file->file) ok = FALSE;
    else
    {
        if (!_sync_file(file->file)) ok = FALSE;
        if (fclose(file->file) == EOF) ok = FALSE;
        file->file = NULL;
    }

    safe_setuid_grab();
    if (!ok)
    {
        /* Leave the previous good savefile untouched */
        (void)remove(file->tmp_path);
    }
    else
    {
        if (file->keep_backup)
            _make_backup(file->path);

#ifdef _SAVEFILE_WINDOWS
        if (rename(file->tmp_path, file->path) != 0)
        {
            /* Destination may still exist (no backup requested): replace it */
            (void)remove(file->path);
            if (rename(file->tmp_path, file->path) != 0)
            {
                char bak[1024];
                strnfmt(bak, sizeof(bak), "%s.bak", file->path);
                if (file->keep_backup) (void)rename(bak, file->path);
                (void)remove(file->tmp_path);
                ok = FALSE;
            }
        }
#else
        /* POSIX rename() atomically replaces the old file */
        if (rename(file->tmp_path, file->path) != 0)
        {
            (void)remove(file->tmp_path);
            ok = FALSE;
        }
        else
            _sync_parent_dir(file->path);
#endif
    }
    safe_setuid_drop();

    free(file);
    return ok;
}

byte savefile_read_byte(savefile_ptr file)
{
    byte c, v;
    int  ch;

    assert(file->type == SAVEFILE_READ);

    ch = getc(file->file);
    if (ch == EOF)
    {
        /* Truncated or corrupt file: remember it so the loader can bail out,
           and feed 0 (not 0xFF) to keep string/loop readers terminating. */
        file->eof = TRUE;
        ch = 0;
    }
    c = (byte)(ch & 0xFF);
    v = c ^ file->xor_byte;
    file->xor_byte = c;
    file->v_check += v;
    file->x_check += file->xor_byte;
    file->pos++;

    return v;
}

void savefile_write_byte(savefile_ptr file, byte v)
{
    assert(file->type == SAVEFILE_WRITE);

    file->xor_byte ^= v;
    putc(file->xor_byte, file->file);
    file->v_check += v;
    file->x_check += file->xor_byte;
    file->pos++;
}

bool savefile_read_bool(savefile_ptr file)
{
    return savefile_read_byte(file);
}

void savefile_write_bool(savefile_ptr file, bool v)
{
    savefile_write_byte(file, v);
}

u16b savefile_read_u16b(savefile_ptr file)
{
    u16b result;

    result = savefile_read_byte(file);
    result |= ((u16b)savefile_read_byte(file)) << 8;

    return result;
}

void savefile_write_u16b(savefile_ptr file, u16b v)
{
    savefile_write_byte(file, v & 0xFF);
    savefile_write_byte(file, (v >> 8) & 0xFF);
}

s16b savefile_read_s16b(savefile_ptr file)
{
    return (s16b)savefile_read_u16b(file);
}

void savefile_write_s16b(savefile_ptr file, s16b v)
{
    savefile_write_u16b(file, (u16b)v);
}

u32b savefile_read_u32b(savefile_ptr file)
{
    u32b result;

    result = savefile_read_byte(file);
    result |= ((u32b)savefile_read_byte(file)) << 8;
    result |= ((u32b)savefile_read_byte(file)) << 16;
    result |= ((u32b)savefile_read_byte(file)) << 24;

    return result;
}

void savefile_write_u32b(savefile_ptr file, u32b v)
{
    savefile_write_byte(file, v & 0xFF);
    savefile_write_byte(file, (v >> 8) & 0xFF);
    savefile_write_byte(file, (v >> 16) & 0xFF);
    savefile_write_byte(file, (v >> 24) & 0xFF);
}

s32b savefile_read_s32b(savefile_ptr file)
{
    return (s32b)savefile_read_u32b(file);
}

void savefile_write_s32b(savefile_ptr file, s32b v)
{
    savefile_write_u32b(file, (u32b)v);
}

void savefile_read_cptr(savefile_ptr file, char *buf, int max)
{
    int i;
    for (i = 0; ; i++)
    {
        byte c = savefile_read_byte(file);
        if (i < max) buf[i] = c;
        if (!c) break;
    }
    buf[max-1] = '\0';
}

string_ptr savefile_read_string(savefile_ptr file)
{
    string_ptr s = string_alloc();
    for (;;)
    {
        byte c = savefile_read_byte(file);
        if (!c) break;
        string_append_c(s, c);
    }
    return s;
}

void savefile_write_cptr(savefile_ptr file, const char *buf)
{
    while (*buf)
        savefile_write_byte(file, *buf++);
    savefile_write_byte(file, 0);
}

void savefile_read_skip(savefile_ptr file, int cb)
{
    for (; cb > 0; cb--)
        savefile_read_byte(file);
}

