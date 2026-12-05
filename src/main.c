/* File: main.c */

/*
 * Copyright (c) 1997 Ben Harrison, and others
 *
 * This software may be copied and distributed for educational, research,
 * and not for profit purposes provided that this copyright and statement
 * are included in all such copies.
 */

#if defined(__EMSCRIPTEN__)
#include <emscripten.h>
#endif

#include "angband.h"
#include "sprint.h"

#if defined(__APPLE__)
#include <mach-o/dyld.h>
#endif


/*
 * Some machines have a "main()" function in their "main-xxx.c" file,
 * all the others use this file for their "main()" function.
 */


#if !defined(MACINTOSH) && (!defined(WINDOWS) || defined(USE_SDL2)) && !defined(ACORN)


/*
 * A hook for "quit()".
 *
 * Close down, then fall back into "quit()".
 */
static void quit_hook(cptr s)
{
	int j;

	/* Unused */
	(void)s;

	/* Scan windows */
	for (j = 8 - 1; j >= 0; j--)
	{
		/* Unused */
		if (!angband_term[j]) continue;

		/* Nuke it */
		term_nuke(angband_term[j]);
	}

#ifdef __EMSCRIPTEN__
	EM_ASM({
		if (window.crawlbandSyncSaves) window.crawlbandSyncSaves();
		if (window.crawlbandOnExit) window.crawlbandOnExit($0, $1 ? UTF8ToString($1) : "");
	}, (s && s[0]) ? 1 : 0, s ? s : "");
#endif
}


/*
 * Note: the private user directory (XDG data dir, e.g.
 * ~/.local/share/CrawlBand) is resolved by private_user_base() in init2.c
 * and created recursively by create_needed_dirs(). The old Angband
 * create_user_dir() helper here only ever created an unused
 * PRIVATE_USER_PATH/<variant> directory (e.g. /var/tmp/<variant>), so it
 * has been removed.
 */

#ifdef USE_SDL2
/*
 * Should the SDL2 desktop frontend be tried when no -m<sys> was given?
 * On X11/Wayland desktops yes; on a bare console (no display) we skip
 * straight to the curses frontend instead of letting SDL2 fail noisily.
 */
static bool sdl2_display_available(void)
{
#if defined(__APPLE__) || defined(_WIN32) || defined(__EMSCRIPTEN__)
	return TRUE;
#else
	cptr disp = getenv("DISPLAY");
	cptr wl = getenv("WAYLAND_DISPLAY");
	cptr drv = getenv("SDL_VIDEODRIVER");

	if (disp && disp[0]) return TRUE;
	if (wl && wl[0]) return TRUE;
	/* Explicit SDL driver request (e.g. "dummy"/"offscreen" for CI) */
	if (drv && drv[0]) return TRUE;
	return FALSE;
#endif
}
#endif /* USE_SDL2 */


/*
 * Initialize and verify the file paths, and the score file.
 *
 * Use the ANGBAND_PATH environment var if possible, else use
 * DEFAULT_PATH, and in either case, branch off appropriately.
 *
 * First, we'll look for the ANGBAND_PATH environment variable,
 * and then look for the files in there. If that doesn't work,
 * we'll try the DEFAULT_PATH constant. So be sure that one of
 * these two things works...
 *
 * We must ensure that the path ends with "PATH_SEP" if needed,
 * since the "init_file_paths()" function will simply append the
 * relevant "sub-directory names" to the given path.
 *
 * Note that the "path" must be "Angband:" for the Amiga, and it
 * is ignored for "VM/ESA", so I just combined the two.
 *
 * Make sure that the path doesn't overflow the buffer. We have
 * to leave enough space for the path separator, directory, and
 * filenames.
 */
#if !defined(AMIGA) && !defined(VM) && !defined(__EMSCRIPTEN__)
static bool main_lib_dir_valid(cptr dir)
{
	char edit_dir[1024];
	char probe[1024];
	FILE *fp;

	if (!dir || !dir[0]) return FALSE;
	path_build(edit_dir, sizeof(edit_dir), dir, "edit");
	path_build(probe, sizeof(probe), edit_dir, "r_info.txt");
	fp = fopen(probe, "rb");
	if (!fp) return FALSE;
	fclose(fp);
	return TRUE;
}

static bool main_get_exe_dir(char *buf, size_t max)
{
	char exe[1024];
	char *slash;
	bool got = FALSE;

	exe[0] = '\0';

#if defined(__linux__)
	{
		ssize_t n = readlink("/proc/self/exe", exe, sizeof(exe) - 1);
		if (n > 0)
		{
			exe[n] = '\0';
			got = TRUE;
		}
	}
#elif defined(__APPLE__)
	{
		uint32_t sz = (uint32_t)sizeof(exe);
		if (_NSGetExecutablePath(exe, &sz) == 0)
			got = TRUE;
	}
#endif

	if (!got && argv0 && argv0[0])
	{
		my_strcpy(exe, argv0, sizeof(exe));
		got = TRUE;
	}
	if (!got) return FALSE;

	slash = strrchr(exe, '/');
#if defined(_WIN32)
	{
		char *bslash = strrchr(exe, '\\');
		if (bslash && (!slash || bslash > slash)) slash = bslash;
	}
#endif
	if (!slash) return FALSE;
	*slash = '\0';
	if (!exe[0]) my_strcpy(buf, "/", max);
	else my_strcpy(buf, exe, max);
	return TRUE;
}
#endif

static void init_stuff(void)
{
	char configpath[512];
	char libpath[512];
	char datapath[512];

#if defined(AMIGA) || defined(VM)

	/* Hack -- prepare "path" */
	strcpy(configpath, "Angband:");
	strcpy(libpath, "Angband:");
	strcpy(datapath, "Angband:");

#elif defined(__EMSCRIPTEN__)

	/* WebAssembly build: read-only preloaded /lib/, IDBFS-backed /persist/ */
	my_strcpy(configpath, "/lib/", sizeof(configpath));
	my_strcpy(libpath, "/lib/", sizeof(libpath));
	my_strcpy(datapath, "/persist/", sizeof(datapath));

#else /* AMIGA / VM / EMSCRIPTEN */

	/* Use the angband_path, or a default */
	my_strcpy(configpath, DEFAULT_CONFIG_PATH, sizeof(configpath));
	my_strcpy(libpath, DEFAULT_LIB_PATH, sizeof(libpath));
	my_strcpy(datapath, DEFAULT_DATA_PATH, sizeof(datapath));

	/* Portable / installed executable-relative lib/ discovery */
	if (!main_lib_dir_valid(libpath))
	{
		char exe_dir[512];
		char cand[1024];
		bool found = FALSE;

		if (main_get_exe_dir(exe_dir, sizeof(exe_dir)))
		{
			static cptr rels[] =
			{
				"lib",
				"../share/crawlband/lib",
				"../Resources/lib",
				"../lib",
				NULL
			};
			int i;

			for (i = 0; rels[i]; i++)
			{
				path_build(cand, sizeof(cand), exe_dir, rels[i]);
				if (main_lib_dir_valid(cand))
				{
					my_strcpy(configpath, cand, sizeof(configpath));
					my_strcpy(libpath, cand, sizeof(libpath));
					my_strcpy(datapath, cand, sizeof(datapath));
					found = TRUE;
					break;
				}
			}
		}

		if (!found)
		{
			static cptr sys_dirs[] =
			{
				"/usr/share/crawlband/lib",
				"/usr/local/share/crawlband/lib",
				NULL
			};
			int i;

			for (i = 0; sys_dirs[i]; i++)
			{
				if (main_lib_dir_valid(sys_dirs[i]))
				{
					my_strcpy(configpath, sys_dirs[i], sizeof(configpath));
					my_strcpy(libpath, sys_dirs[i], sizeof(libpath));
					my_strcpy(datapath, sys_dirs[i], sizeof(datapath));
					break;
				}
			}
		}
	}

#if !defined(_WIN32) && !defined(PRIVATE_USER_PATH)
	/* If resolved lib/ is read-only (e.g. /usr/share/crawlband/lib) or lives
	 * inside a signed macOS .app bundle, store user saves, scores, and SDL2
	 * layout safely outside the bundle/system tree. */
	if (access(datapath, W_OK) != 0
# if defined(__APPLE__)
		|| strstr(datapath, ".app/Contents/") != NULL
# endif
	)
	{
		cptr xdg = getenv("XDG_DATA_HOME");
		cptr home = getenv("HOME");

# if defined(__APPLE__)
		if (home && home[0])
		{
			char app_support[512];
			path_build(app_support, sizeof(app_support), home, "Library/Application Support");
			path_build(datapath, sizeof(datapath), app_support, "CrawlBand");
		}
		else
# endif
		if (xdg && xdg[0])
		{
			path_build(datapath, sizeof(datapath), xdg, "crawlband");
		}
		else if (home && home[0])
		{
			char local_share[512];
			path_build(local_share, sizeof(local_share), home, ".local/share");
			path_build(datapath, sizeof(datapath), local_share, "crawlband");
		}
	}
#endif

	/* Make sure they're terminated */
	configpath[511] = '\0';
	libpath[511] = '\0';
	datapath[511] = '\0';

	/* Hack -- Add a path separator (only if needed) */
	if (!suffix(configpath, PATH_SEP)) my_strcat(configpath, PATH_SEP, sizeof(configpath));
	if (!suffix(libpath, PATH_SEP)) my_strcat(libpath, PATH_SEP, sizeof(libpath));
	if (!suffix(datapath, PATH_SEP)) my_strcat(datapath, PATH_SEP, sizeof(datapath));


#endif /* AMIGA / VM */

	/* Initialize */
	init_file_paths(configpath, libpath, datapath);
}



/*
 * Handle a "-d<what>=<path>" option
 *
 * The "<what>" can be any string starting with the same letter as the
 * name of a subdirectory of the "lib" folder (i.e. "i" or "info").
 *
 * The "<path>" can be any legal path for the given system, and should
 * not end in any special path separator (i.e. "/tmp" or "~/.ang-info").
 */
static void change_path(cptr info)
{
	cptr s;

	/* Find equal sign */
	s = my_strchr(info, '=');

	/* Verify equal sign */
	if (!s) quit_fmt("Try '-d<what>=<path>' not '-d%s'", info);

	/* Analyze */
	switch (tolower(info[0]))
	{
		case 'a':
		{
            z_string_free(ANGBAND_DIR_APEX);
            ANGBAND_DIR_APEX = z_string_make(s+1);
			break;
		}

		case 'f':
		{
            z_string_free(ANGBAND_DIR_FILE);
            ANGBAND_DIR_FILE = z_string_make(s+1);
			break;
		}

		case 'h':
		{
            z_string_free(ANGBAND_DIR_HELP);
            ANGBAND_DIR_HELP = z_string_make(s+1);
			break;
		}

		case 'i':
		{
            z_string_free(ANGBAND_DIR_INFO);
            ANGBAND_DIR_INFO = z_string_make(s+1);
			break;
		}

		case 'u':
		{
            z_string_free(ANGBAND_DIR_USER);
            ANGBAND_DIR_USER = z_string_make(s+1);
			break;
		}

                /*added pref because it's missing*/
		/*--phantom*/
                case 'p':
                {
                        z_string_free(ANGBAND_DIR_PREF);
                        ANGBAND_DIR_PREF = z_string_make(s+1);
                        break;
                }

		case 'x':
		{
            z_string_free(ANGBAND_DIR_XTRA);
            ANGBAND_DIR_XTRA = z_string_make(s+1);
			break;
		}

#ifdef VERIFY_SAVEFILE

		case 'b':
		case 'd':
		case 'e':
		case 's':
		{
			quit_fmt("Restricted option '-d%s'", info);
		}

#else /* VERIFY_SAVEFILE */

		case 'b':
		{
            z_string_free(ANGBAND_DIR_BONE);
            ANGBAND_DIR_BONE = z_string_make(s+1);
			break;
		}

		case 'd':
		{
            z_string_free(ANGBAND_DIR_DATA);
            ANGBAND_DIR_DATA = z_string_make(s+1);
			break;
		}

		case 'e':
		{
            z_string_free(ANGBAND_DIR_EDIT);
            ANGBAND_DIR_EDIT = z_string_make(s+1);
			break;
		}

		case 's':
		{
            z_string_free(ANGBAND_DIR_SAVE);
            ANGBAND_DIR_SAVE = z_string_make(s+1);
			break;
		}

		case 'z':
		{
            z_string_free(ANGBAND_DIR_SCRIPT);
            ANGBAND_DIR_SCRIPT = z_string_make(s+1);
			break;
		}

#endif /* VERIFY_SAVEFILE */

		default:
		{
			quit_fmt("Bad semantics in '-d%s'", info);
		}
	}
}


/*
 * Simple "main" function for multiple platforms.
 *
 * Note the special "--" option which terminates the processing of
 * standard options. All non-standard options (if any) are passed
 * directly to the "init_xxx()" function.
 */
int main(int argc, char *argv[])
{
	int i;

	bool done = FALSE;

	bool new_game = FALSE;

	cptr mstr = NULL;

	bool args = TRUE;


	/* Save the "program name" XXX XXX XXX */
	argv0 = argv[0];

#ifdef SET_UID

	/* Default permissions on files */
	(void)umask(022);

#endif


	/* Get the file paths */
	init_stuff();


#ifdef SET_UID

	/* Get the user id (?) */
	player_uid = getuid();

#ifdef VMS
	/* Mega-Hack -- Factor group id */
	player_uid += (getgid() * 1000);
#endif

# ifdef SAFE_SETUID

#  ifdef _POSIX_SAVED_IDS

	/* Save some info for later */
	player_euid = geteuid();
	player_egid = getegid();

#  endif

#  if 0	/* XXX XXX XXX */

	/* Redundant setting necessary in case root is running the game */
	/* If not root or game not setuid the following two calls do nothing */

	if (setgid(getegid()) != 0)
	{
		quit("setgid(): cannot set permissions correctly!");
	}

	if (setuid(geteuid()) != 0)
	{
		quit("setuid(): cannot set permissions correctly!");
	}

#  endif

# endif

#endif


	/* Drop permissions */
	safe_setuid_drop();


#ifdef SET_UID

	/* Initialize the "time" checker */
	if (check_time_init() || check_time())
	{
		quit("The gates to Angband are closed (bad time).");
	}

	/* Initialize the "load" checker */
	if (check_load_init() || check_load())
	{
		quit("The gates to Angband are closed (bad load).");
	}

	/* Acquire the "user name" as a default player name */
	user_name(player_name, player_uid);

#endif /* SET_UID */


	/* Process the command line arguments */
	for (i = 1; args && (i < argc); i++)
	{
		/* Require proper options */
		if (argv[i][0] != '-') goto usage;

		if (package_test_parse_arg(argv[i])) continue;

#if defined(__APPLE__)
		/* Ignore macOS LaunchServices process serial number arguments */
		if (prefix(argv[i], "-psn_")) continue;
#endif

		/* Analyze option */
		switch (argv[i][1])
		{
			case 'N':
			case 'n':
			{
				new_game = TRUE;
				break;
			}

			case 'F':
			case 'f':
			{
				arg_fiddle = TRUE;
				break;
			}

			case 'W':
			case 'w':
			{
				arg_wizard = TRUE;
				break;
			}

			case 'V':
			case 'v':
			{
				arg_sound = TRUE;
				break;
			}

			case 'G':
			case 'g':
			{
				/* HACK - Graphics mode switches on the original tiles */
				arg_graphics = GRAPHICS_ORIGINAL;
				break;
			}

			case 'R':
			case 'r':
			{
				arg_force_roguelike = TRUE;
				break;
			}

			case 'O':
			case 'o':
			{
				arg_force_original = TRUE;
				break;
			}

			case 'u':
			case 'U':
			{
				cptr uname = NULL;
				if (argv[i][2])
					uname = &argv[i][2];
				else if (i + 1 < argc)
					uname = argv[++i];
				else
					goto usage;
				my_strcpy(player_name, uname, sizeof(player_name));
				break;
			}

			case 'S':
			{
				cptr slug = NULL;
				if (argv[i][2])
					slug = &argv[i][2];
				else if (i + 1 < argc)
					slug = argv[++i];
				else
					goto usage;
				sprint_set_cli_slug(slug);
				if (!player_name[0])
					snprintf(player_name, sizeof(player_name), "sprint_%s", slug);
				break;
			}

			/*locks player name for server play*/
			/*--phantom*/
			case 'l':
			case 'L':
			{
				arg_lock_name = TRUE;
				break;
			}

			case 'P':
			case 'p':
			{
				arg_protected_session = TRUE;
				break;
			}

			case 'Q':
			case 'q':
			{
				arg_quickstart = TRUE;
				quickstart = TRUE;
				break;
			}

			case 'H':
			case 'h':
			{
				arg_webclient = TRUE;
				break;
			}

			case 'm':
			{
				if (!argv[i][2]) goto usage;
				mstr = &argv[i][2];
				break;
			}

			case 'M':
			{
				arg_monochrome = TRUE;
				break;
			}

			case 'd':
			case 'D':
			{
				change_path(&argv[i][2]);
				break;
			}


			case '-':
			{
				if (streq(argv[i], "--"))
				{
					argv[i] = argv[0];
					argc = argc - i;
					argv = argv + i;
					args = FALSE;
				}
				else if (prefix(argv[i], "---"))
				{
					argv[i - 1] = argv[0];
					argv[i] = argv[i] + 2;
					argc = argc - i + 1;
					argv = argv + i - 1;
					args = FALSE;
				}
				else
				{
					goto usage;
				}
				break;
			}

			default:
			usage:
			{
				/* Dump usage information */
				puts("Usage: crawlband [options] [-- subopts]");
				puts("");
				puts("  -n       Start a new character");
				puts("  -f       Request fiddle mode");
				puts("  -w       Request wizard mode");
				puts("  -v       Request sound mode");
				puts("  -g       Request graphics mode");
				puts("  -o       Request original keyset");
				puts("  -r       Request rogue-like keyset");
				puts("  -M       Request monochrome mode");
				puts("  -p       Request protected session mode");
				puts("  -q       Quick Start a new character");
				puts("  -h       Request web-hosted mode");
				puts("            (for angband.live, implies -p)");
				puts("");
				puts("  -u<who>  Use your <who> savefile");
				puts("  -m<sys>  Force 'main-<sys>.c' usage");
				puts("  -d<def>  Define a 'lib' dir sub-path");
				puts("");
				puts("  -t[=<logpath>] Run a release smoke test");
				puts("  -T[=<logpath>] Run a headless release smoke test");
				puts("");

#ifdef USE_SDL2
				puts("  -msdl2   To use the SDL2 desktop client (default on desktops)");
#endif /* USE_SDL2 */

#ifdef USE_SDL
				puts("  -msdl    To use legacy SDL 1.2");
#endif /* USE_SDL */

#ifdef USE_X11
				puts("  -mx11    To use X11");
				puts("  --       Sub options");
				puts("  -- -d    Set display name");
				puts("  -- -o    Request old 8x8 tile graphics");
				puts("  -- -a    Request Adam Bolt 16x16 tile graphics");
				puts("  -- -b    Request Bigtile graphics mode");
				puts("  -- -s    Turn off smoothscaling graphics");
				puts("  -- -n#   Number of terms to use");
				puts("");
#endif /* USE_X11 */

#ifdef USE_GCU
				puts("  -mgcu    To use GCU (GNU Curses)");
#endif /* USE_GCU */

				/* Actually abort the process */
				quit(NULL);
			}
		}
	}

	/* Hack -- Forget standard args */
	if (args)
	{
		argc = 1;
		argv[1] = NULL;
	}

#ifdef __EMSCRIPTEN__
	/* Client-side WASM runs single-user in the browser with IDBFS rather
	 * than on a shared angband.live server requiring flock() session locks. */
	arg_webclient = FALSE;
	arg_protected_session = FALSE;
#endif

	if (arg_webclient) arg_protected_session = TRUE;

	if (arg_test) package_test_install_hooks();

	/* Process the player name */
	process_player_name(TRUE);

	/* Create any missing directories */
	create_needed_dirs();

	if (arg_test && arg_test_headless)
		return package_test_finish(package_test_run(TRUE));

	/* Install "quit" hook */
	if (!arg_test) quit_aux = quit_hook;



#ifdef USE_SDL2
	/* Attempt to use the "main-sdl2.c" desktop client (flagship) */
	if (!done && ((!mstr && sdl2_display_available()) || (mstr && streq(mstr, "sdl2"))))
	{
		extern errr init_sdl2(int, char**);
		if (0 == init_sdl2(argc, argv))
		{
			ANGBAND_SYS = "sdl2";
			done = TRUE;
		}
	}
#endif

#ifdef USE_SDL
	/* Attempt to use the "main-sdl.c" support */
	if (!done && (!mstr || (streq(mstr, "sdl"))))
	{
		extern errr init_sdl(int, char**);
		if (0 == init_sdl(argc, argv))
		{
			ANGBAND_SYS = "sdl";
			done = TRUE;
		}
	}
#endif

#ifdef USE_X11
	/* Attempt to use the "main-x11.c" support */
	if (!done && (!mstr || (streq(mstr, "x11"))))
	{
		extern errr init_x11(int, char**);
		if (0 == init_x11(argc, argv))
		{
			ANGBAND_SYS = "x11";
			done = TRUE;
		}
	}
#endif

#ifdef USE_GCU
	/* Attempt to use the "main-gcu.c" support */
	if (!done && (!mstr || (streq(mstr, "gcu"))))
	{
		extern errr init_gcu(int, char**);
		if (0 == init_gcu(argc, argv))
		{
			ANGBAND_SYS = "gcu";
			done = TRUE;
		}
	}
#endif

	/* Make sure we have a display! */
	if (!done) quit("Unable to prepare any 'display module'!");


	/* Catch nasty signals */
	signals_init();

	/* Initialize */
	init_angband();

	if (arg_test)
	{
		int test_status = package_test_run(FALSE);

		Term_clear();
		c_prt(TERM_YELLOW, "CrawlBand release smoke test", 0, 0);
		Term_fresh();
		package_test_log("Frontend final render: completed");
		return package_test_finish(test_status);
	}

        /* Play the game */
	play_game(new_game);

	/* Quit */
	quit(NULL);

	/* Exit */
	return (0);
}

#endif
