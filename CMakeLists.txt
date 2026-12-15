cmake_minimum_required(VERSION 3.16)

project(CrawlBand
    VERSION 7.3.5
    LANGUAGES C
)

set(CRAWLBAND_PACKAGE "crawlband")
set(CRAWLBAND_VERSION_STR "7.3.pipari.5")

# Default to Release (-O2) for single-config generators if not specified
if(NOT CMAKE_CONFIGURATION_TYPES AND NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE "Release" CACHE STRING "Build type (Release, Debug, RelWithDebInfo)" FORCE)
endif()

include(CheckIncludeFile)
include(CheckFunctionExists)
include(CheckSymbolExists)
include(GNUInstallDirs)

# ----------------------------------------------------------------------------
# Build Options
# ----------------------------------------------------------------------------
if(WIN32 OR EMSCRIPTEN)
    set(_crawlband_default_gcu OFF)
else()
    set(_crawlband_default_gcu ON)
endif()

option(ENABLE_SDL2         "Build the flagship SDL2 desktop frontend" ON)
option(ENABLE_GCU          "Build the ncurses (GCU) terminal frontend" ${_crawlband_default_gcu})
option(ENABLE_X11          "Build the legacy X11 frontend (opt-in)" OFF)
option(ENABLE_XTRA_COLOURS "Enable 32-color palette support" ON)
option(ENABLE_NO_INSTALL   "Run in-place from repository root using ./lib/" ON)
option(ENABLE_PRIVATE_DIRS "Store user saves/prefs/scores in private XDG/home dir" OFF)
option(ENABLE_SANITIZERS   "Enable AddressSanitizer + UndefinedBehaviorSanitizer" OFF)

# ----------------------------------------------------------------------------
# Platform & Header / Function Probes (for generated autoconf.h)
# ----------------------------------------------------------------------------
check_include_file("dirent.h"    HAVE_DIRENT_H)
check_include_file("fcntl.h"     HAVE_FCNTL_H)
check_include_file("inttypes.h"  HAVE_INTTYPES_H)
check_include_file("stdbool.h"   HAVE_STDBOOL_H)
check_include_file("stdint.h"    HAVE_STDINT_H)
check_include_file("stdio.h"     HAVE_STDIO_H)
check_include_file("stdlib.h"    HAVE_STDLIB_H)
check_include_file("strings.h"   HAVE_STRINGS_H)
check_include_file("string.h"    HAVE_STRING_H)
check_include_file("sys/stat.h"  HAVE_SYS_STAT_H)
check_include_file("sys/types.h" HAVE_SYS_TYPES_H)
check_include_file("unistd.h"    HAVE_UNISTD_H)

check_function_exists(mkdir      HAVE_MKDIR)
check_function_exists(mkstemp    HAVE_MKSTEMP)
check_function_exists(setegid    HAVE_SETEGID)
check_function_exists(setresgid  HAVE_SETRESGID)
check_function_exists(stat       HAVE_STAT)
check_function_exists(usleep     HAVE_USLEEP)

# ----------------------------------------------------------------------------
# Data Paths
# ----------------------------------------------------------------------------
if(ENABLE_NO_INSTALL)
    set(DEFAULT_CONFIG_PATH "./lib/")
    set(DEFAULT_LIB_PATH    "./lib/")
    set(DEFAULT_DATA_PATH   "./lib/")
else()
    set(DEFAULT_CONFIG_PATH "${CMAKE_INSTALL_FULL_SYSCONFDIR}/${CRAWLBAND_PACKAGE}/")
    set(DEFAULT_LIB_PATH    "${CMAKE_INSTALL_FULL_DATADIR}/${CRAWLBAND_PACKAGE}/")
    set(DEFAULT_DATA_PATH   "${CMAKE_INSTALL_FULL_LOCALSTATEDIR}/games/${CRAWLBAND_PACKAGE}/")
endif()

set(USE_PRIVATE_PATHS OFF)
if(ENABLE_PRIVATE_DIRS OR NOT ENABLE_NO_INSTALL)
    set(USE_PRIVATE_PATHS ON)
endif()

# ----------------------------------------------------------------------------
# Frontend Dependencies
# ----------------------------------------------------------------------------
find_package(PkgConfig QUIET)

set(CRAWLBAND_FRONTEND_SOURCES "")
set(CRAWLBAND_EXTRA_LIBS "")
set(CRAWLBAND_EXTRA_INCLUDES "")
set(CRAWLBAND_EXTRA_CFLAGS "")

set(USE_SDL2 OFF)
set(HAVE_LIBPNG OFF)
if(EMSCRIPTEN)
    # Emscripten provides SDL2, SDL2_ttf, libpng, and zlib as built-in ports
    set(USE_SDL2 ON)
    set(HAVE_LIBPNG ON)
    set(ENABLE_GCU OFF)
    set(ENABLE_X11 OFF)
    list(APPEND CRAWLBAND_FRONTEND_SOURCES
        src/main-sdl2.c
        src/sdl2-tiles.c
        src/sdl2-vfx.c
        src/sdl2-audio.c
    )
elseif(ENABLE_SDL2)
    set(_sdl2_ok FALSE)
    if(PKG_CONFIG_FOUND)
        pkg_check_modules(SDL2 IMPORTED_TARGET sdl2)
        pkg_check_modules(SDL2_TTF IMPORTED_TARGET SDL2_ttf)
        if(SDL2_FOUND AND SDL2_TTF_FOUND)
            list(APPEND CRAWLBAND_EXTRA_LIBS PkgConfig::SDL2 PkgConfig::SDL2_TTF)
            set(_sdl2_ok TRUE)
        endif()
    endif()
    if(NOT _sdl2_ok)
        find_package(SDL2 REQUIRED)
        find_package(SDL2_ttf REQUIRED)
        if(TARGET SDL2::SDL2)
            list(APPEND CRAWLBAND_EXTRA_LIBS SDL2::SDL2)
        else()
            list(APPEND CRAWLBAND_EXTRA_INCLUDES ${SDL2_INCLUDE_DIRS})
            list(APPEND CRAWLBAND_EXTRA_LIBS ${SDL2_LIBRARIES})
        endif()
        if(TARGET SDL2_ttf::SDL2_ttf)
            list(APPEND CRAWLBAND_EXTRA_LIBS SDL2_ttf::SDL2_ttf)
        else()
            list(APPEND CRAWLBAND_EXTRA_INCLUDES ${SDL2_TTF_INCLUDE_DIRS})
            list(APPEND CRAWLBAND_EXTRA_LIBS ${SDL2_TTF_LIBRARIES})
        endif()
        set(_sdl2_ok TRUE)
    endif()

    # Link libpng when available (for 5-layer CC0 PNG tile atlas support)
    find_package(PNG QUIET)
    if(PNG_FOUND)
        list(APPEND CRAWLBAND_EXTRA_LIBS PNG::PNG)
        set(HAVE_LIBPNG ON)
    endif()

    if(_sdl2_ok)
        set(USE_SDL2 ON)
        list(APPEND CRAWLBAND_FRONTEND_SOURCES
            src/main-sdl2.c
            src/sdl2-tiles.c
        src/sdl2-vfx.c
        src/sdl2-audio.c
        )
    endif()
endif()

set(USE_GCU OFF)
set(USE_NCURSES OFF)
set(HAVE_MVWADDNWSTR OFF)
set(HAVE_USE_DEFAULT_COLORS OFF)
set(HAVE_CAN_CHANGE_COLOR OFF)
if(ENABLE_GCU)
    set(_gcu_ok FALSE)
    if(PKG_CONFIG_FOUND)
        pkg_check_modules(NCURSESW IMPORTED_TARGET ncursesw)
        if(NCURSESW_FOUND)
            list(APPEND CRAWLBAND_EXTRA_LIBS PkgConfig::NCURSESW)
            set(_gcu_ok TRUE)
            set(CMAKE_REQUIRED_INCLUDES ${NCURSESW_INCLUDE_DIRS})
            set(CMAKE_REQUIRED_LIBRARIES ${NCURSESW_LINK_LIBRARIES})
        endif()
    endif()
    if(NOT _gcu_ok)
        set(CURSES_NEED_NCURSES TRUE)
        set(CURSES_NEED_WIDE TRUE)
        find_package(Curses REQUIRED)
        list(APPEND CRAWLBAND_EXTRA_INCLUDES ${CURSES_INCLUDE_DIRS})
        list(APPEND CRAWLBAND_EXTRA_LIBS ${CURSES_LIBRARIES})
        set(CMAKE_REQUIRED_INCLUDES ${CURSES_INCLUDE_DIRS})
        set(CMAKE_REQUIRED_LIBRARIES ${CURSES_LIBRARIES})
        set(_gcu_ok TRUE)
    endif()

    if(_gcu_ok)
        check_function_exists(mvwaddnwstr        HAVE_MVWADDNWSTR)
        check_function_exists(use_default_colors HAVE_USE_DEFAULT_COLORS)
        check_function_exists(can_change_color   HAVE_CAN_CHANGE_COLOR)
        set(CMAKE_REQUIRED_INCLUDES "")
        set(CMAKE_REQUIRED_LIBRARIES "")
        set(USE_GCU ON)
        set(USE_NCURSES ON)
        list(APPEND CRAWLBAND_FRONTEND_SOURCES src/main-gcu.c)
    endif()
endif()

set(USE_X11 OFF)
if(ENABLE_X11)
    find_package(X11 REQUIRED)
    set(USE_X11 ON)
    list(APPEND CRAWLBAND_EXTRA_LIBS X11::X11)
    list(APPEND CRAWLBAND_FRONTEND_SOURCES src/main-x11.c)
endif()

if(NOT CRAWLBAND_FRONTEND_SOURCES)
    message(FATAL_ERROR "At least one frontend (ENABLE_SDL2, ENABLE_GCU, or ENABLE_X11) must be enabled.")
endif()

# ----------------------------------------------------------------------------
# Generate autoconf.h in the out-of-tree build directory
# ----------------------------------------------------------------------------
set(_ac_lines "/* Generated by CMakeLists.txt -- do not edit manually. */\n")
macro(_ac_define_bool NAME COND)
    if(${COND})
        string(APPEND _ac_lines "#define ${NAME} 1\n")
    else()
        string(APPEND _ac_lines "/* #undef ${NAME} */\n")
    endif()
endmacro()
macro(_ac_define_str NAME VAL)
    string(APPEND _ac_lines "#define ${NAME} \"${VAL}\"\n")
endmacro()

_ac_define_bool(ALLOW_XTRA_COLOURS      ENABLE_XTRA_COLOURS)
_ac_define_str (DEFAULT_CONFIG_PATH     "${DEFAULT_CONFIG_PATH}")
_ac_define_str (DEFAULT_DATA_PATH       "${DEFAULT_DATA_PATH}")
_ac_define_str (DEFAULT_LIB_PATH        "${DEFAULT_LIB_PATH}")
_ac_define_bool(HAVE_CAN_CHANGE_COLOR   HAVE_CAN_CHANGE_COLOR)
_ac_define_bool(HAVE_DIRENT_H           HAVE_DIRENT_H)
_ac_define_bool(HAVE_FCNTL_H            HAVE_FCNTL_H)
_ac_define_bool(HAVE_INTTYPES_H         HAVE_INTTYPES_H)
_ac_define_bool(HAVE_LIBPNG             HAVE_LIBPNG)
_ac_define_bool(HAVE_MKDIR              HAVE_MKDIR)
_ac_define_bool(HAVE_MKSTEMP            HAVE_MKSTEMP)
_ac_define_bool(HAVE_MVWADDNWSTR        HAVE_MVWADDNWSTR)
_ac_define_bool(HAVE_SETEGID            HAVE_SETEGID)
_ac_define_bool(HAVE_SETRESGID          HAVE_SETRESGID)
_ac_define_bool(HAVE_STAT               HAVE_STAT)
_ac_define_bool(HAVE_STDBOOL_H          HAVE_STDBOOL_H)
_ac_define_bool(HAVE_STDINT_H           HAVE_STDINT_H)
_ac_define_bool(HAVE_STDIO_H            HAVE_STDIO_H)
_ac_define_bool(HAVE_STDLIB_H           HAVE_STDLIB_H)
_ac_define_bool(HAVE_STRINGS_H          HAVE_STRINGS_H)
_ac_define_bool(HAVE_STRING_H           HAVE_STRING_H)
_ac_define_bool(HAVE_SYS_STAT_H         HAVE_SYS_STAT_H)
_ac_define_bool(HAVE_SYS_TYPES_H        HAVE_SYS_TYPES_H)
_ac_define_bool(HAVE_UNISTD_H           HAVE_UNISTD_H)
_ac_define_bool(HAVE_USE_DEFAULT_COLORS HAVE_USE_DEFAULT_COLORS)
_ac_define_bool(HAVE_USLEEP             HAVE_USLEEP)
_ac_define_str (PACKAGE                 "${CRAWLBAND_PACKAGE}")
_ac_define_str (PACKAGE_NAME            "CrawlBand")
_ac_define_str (PACKAGE_VERSION         "${CRAWLBAND_VERSION_STR}")
_ac_define_str (VERSION                 "${CRAWLBAND_VERSION_STR}")
string(APPEND _ac_lines "#define RETSIGTYPE void\n")
string(APPEND _ac_lines "#define STDC_HEADERS 1\n")
if(USE_PRIVATE_PATHS)
    string(APPEND _ac_lines "#define USE_PRIVATE_PATHS 1\n")
    string(APPEND _ac_lines "#define PRIVATE_USER_PATH \"/var/tmp\"\n")
endif()
_ac_define_bool(USE_GCU                 USE_GCU)
_ac_define_bool(USE_NCURSES             USE_NCURSES)
_ac_define_bool(USE_SDL2                USE_SDL2)
_ac_define_bool(USE_X11                 USE_X11)

file(WRITE "${CMAKE_CURRENT_BINARY_DIR}/autoconf.h.tmp" "${_ac_lines}")
configure_file(
    "${CMAKE_CURRENT_BINARY_DIR}/autoconf.h.tmp"
    "${CMAKE_CURRENT_BINARY_DIR}/autoconf.h"
    COPYONLY
)

# ----------------------------------------------------------------------------
# Core Engine Sources (matching src/Makefile.src)
# ----------------------------------------------------------------------------
set(CRAWLBAND_CORE_SOURCES
    src/c-string.c
    src/c-vec.c
    src/z-doc.c
    src/z-form.c
    src/z-rand.c
    src/z-term.c
    src/z-util.c
    src/z-virt.c
    src/main.c
    src/alky.c
    src/archer.c
    src/arky.c
    src/artifact.c
    src/autopick.c
    src/virtue.c
    src/bard.c
    src/beastmaster.c
    src/beorning.c
    src/berserker.c
    src/birth.c
    src/bldg.c
    src/blood_knight.c
    src/blood_mage.c
    src/bluemage.c
    src/cavalry.c
    src/cave.c
    src/cb_options.c
    src/chaoswar.c
    src/classes.c
    src/cmd1.c
    src/cmd2.c
    src/cmd3.c
    src/cmd4.c
    src/cmd5.c
    src/cmd6.c
    src/combat.c
    src/corny.c
    src/crawlband_sets.c
    src/sprint.c
    src/crawlband_ux.c
    src/death_log.c
    src/demigod.c
    src/devicemaster.c
    src/devices.c
    src/disciple.c
    src/do-spell.c
    src/doppelganger.c
    src/duelist.c
    src/dungeon.c
    src/ego.c
    src/effects.c
    src/equip.c
    src/fear.c
    src/files.c
    src/flavor.c
    src/floors.c
    src/force_trainer.c
    src/generate.c
    src/gf.c
    src/graymage.c
    src/grid.c
    src/hex.c
    src/highmage.c
    src/hissatsu.c
    src/home.c
    src/igor.c
    src/init1.c
    src/init2.c
    src/int-map.c
    src/inv.c
    src/karrot.c
    src/lawyer.c
    src/load.c
    src/mage.c
    src/magic_eater.c
    src/mauler.c
    src/melee1.c
    src/melee2.c
    src/menu.c
    src/message.c
    src/mindcrafter.c
    src/mirror_master.c
    src/mon.c
    src/mon_info.c
    src/monk.c
    src/monspell.c
    src/monster.c
    src/monster1.c
    src/monster2.c
    src/mspells1.c
    src/mspells2.c
    src/mut.c
    src/mut_a.c
    src/mystic.c
    src/necromancer.c
    src/ninja.c
    src/ninjalaw.c
    src/obj.c
    src/obj_info.c
    src/obj_prompt.c
    src/object1.c
    src/object2.c
    src/object3.c
    src/obj_kind.c
    src/pack.c
    src/paladin.c
    src/personality.c
    src/polly.c
    src/priest.c
    src/psion.c
    src/py_birth.c
    src/py_info.c
    src/py_throw.c
    src/quest.c
    src/quiver.c
    src/races.c
    src/races_a.c
    src/races_k.c
    src/races_mf.c
    src/r_angel.c
    src/r_centip.c
    src/r_demon.c
    src/r_dragon.c
    src/r_elem.c
    src/r_eye.c
    src/r_giant.c
    src/r_golem.c
    src/r_hound.c
    src/r_hydra.c
    src/r_jelly.c
    src/r_leprec.c
    src/r_lich.c
    src/r_mimic.c
    src/r_mummy.c
    src/r_orc.c
    src/r_poss.c
    src/r_pump.c
    src/r_quyl.c
    src/r_rag.c
    src/r_spider.c
    src/r_ring.c
    src/r_sword.c
    src/r_troll.c
    src/r_vamp.c
    src/r_vortex.c
    src/r_xorn.c
    src/racial.c
    src/ragemage.c
    src/randname.c
    src/ranger.c
    src/rect.c
    src/red_mage.c
    src/resist.c
    src/rogue.c
    src/rooms.c
    src/rune_kt.c
    src/samurai.c
    src/save.c
    src/savefile.c
    src/scores.c
    src/scout.c
    src/shop.c
    src/skillmaster.c
    src/skills.c
    src/sniper.c
    src/sorcerer.c
    src/spells.c
    src/spells1.c
    src/spells2.c
    src/spells3.c
    src/spells_a.c
    src/spells_c.c
    src/spells_h.c
    src/spells_m.c
    src/spells_s.c
    src/spoilers.c
    src/str-map.c
    src/streams.c
    src/tables.c
    src/timelord.c
    src/tourist.c
    src/troika.c
    src/ui-tile-query.c
    src/util.c
    src/variable.c
    src/variant.c
    src/warlock.c
    src/warrior.c
    src/warrior_mage.c
    src/weaponmaster.c
    src/weaponsmith.c
    src/werewolf.c
    src/wild.c
    src/wild_realm.c
    src/wild_talent.c
    src/wizard1.c
    src/wizard2.c
    src/wiz_obj.c
    src/xtra1.c
    src/xtra2.c
    src/yellow_mage.c
    src/yeqrezh.c
)

# ----------------------------------------------------------------------------
# Executable Target
# ----------------------------------------------------------------------------
add_executable(crawlband
    ${CRAWLBAND_CORE_SOURCES}
    ${CRAWLBAND_FRONTEND_SOURCES}
)
if(WIN32)
    target_sources(crawlband PRIVATE share/crawlband.rc)
endif()

set_target_properties(crawlband PROPERTIES
    C_STANDARD 99
    C_STANDARD_REQUIRED ON
    C_EXTENSIONS ON
)

target_include_directories(crawlband PRIVATE
    "${CMAKE_CURRENT_BINARY_DIR}"
    "${CMAKE_CURRENT_SOURCE_DIR}/src"
    ${CRAWLBAND_EXTRA_INCLUDES}
)

target_compile_definitions(crawlband PRIVATE
    HAVE_CONFIG_H
    BUILD_ID=${CRAWLBAND_VERSION_STR}
)

if(CMAKE_C_COMPILER_ID MATCHES "GNU|Clang|AppleClang")
    target_compile_options(crawlband PRIVATE
        -Wall -Wextra
        -Wno-unused-parameter
        -Wno-missing-field-initializers
        -Wdeclaration-after-statement
        $<$<CONFIG:Release>:-O2>
        $<$<CONFIG:Debug>:-O0 -g -fno-omit-frame-pointer>
    )
    if(ENABLE_SANITIZERS)
        target_compile_options(crawlband PRIVATE -fsanitize=address,undefined -fno-omit-frame-pointer)
        target_link_options(crawlband PRIVATE -fsanitize=address,undefined)
    endif()
endif()

target_link_libraries(crawlband PRIVATE ${CRAWLBAND_EXTRA_LIBS})
if(EMSCRIPTEN)
    set(CRAWLBAND_WASM_LIB_DIR "${CMAKE_CURRENT_SOURCE_DIR}/lib" CACHE PATH "Staged lib/ directory preloaded into WASM /lib")
    set_target_properties(crawlband PROPERTIES SUFFIX ".js")
    target_compile_options(crawlband PRIVATE
        -sUSE_SDL=2
        -sUSE_SDL_TTF=2
        -sUSE_LIBPNG=1
        -sUSE_ZLIB=1
    )
    target_link_options(crawlband PRIVATE
        -sUSE_SDL=2
        -sUSE_SDL_TTF=2
        -sUSE_LIBPNG=1
        -sUSE_ZLIB=1
        -sASYNCIFY
        -sASYNCIFY_STACK_SIZE=262144
        -sSTACK_SIZE=2097152
        -sALLOW_MEMORY_GROWTH=1
        -sINITIAL_MEMORY=67108864
        -sMODULARIZE=1
        -sEXPORT_NAME=createCrawlBandModule
        "-sEXPORTED_FUNCTIONS=['_main','_crawlband_web_toggle_tiles','_crawlband_web_get_tile_mode','_crawlband_web_resize','_crawlband_web_send_key','_crawlband_web_set_vfx','_crawlband_web_set_audio','_crawlband_web_set_compact','_crawlband_web_set_input_mode']"
        "-sEXPORTED_RUNTIME_METHODS=['FS','IDBFS','ccall','cwrap']"
        -lidbfs.js
        -sNO_EXIT_RUNTIME=1
        --preload-file "${CRAWLBAND_WASM_LIB_DIR}@/lib"
    )
endif()
if(WIN32 AND USE_SDL2)
    # MSYS2 sdl2.pc links -lSDL2main -mwindows; redirect src/main.c entry point cleanly.
    set_source_files_properties(src/main.c PROPERTIES COMPILE_DEFINITIONS "main=SDL_main")
endif()
if(UNIX)
    target_link_libraries(crawlband PRIVATE m)
endif()
if(APPLE)
    target_link_options(crawlband PRIVATE -Wl,-headerpad_max_install_names)
endif()

# ----------------------------------------------------------------------------
# Install Rules (works for both system /usr and user ~/.local prefixes)
# ----------------------------------------------------------------------------
install(TARGETS crawlband RUNTIME DESTINATION "${CMAKE_INSTALL_BINDIR}")
install(DIRECTORY lib/
    DESTINATION "${CMAKE_INSTALL_DATADIR}/${CRAWLBAND_PACKAGE}/lib"
    PATTERN "Makefile" EXCLUDE
    PATTERN "delete.me" EXCLUDE
)
if(UNIX AND NOT APPLE)
    install(FILES share/crawlband.desktop
        DESTINATION "${CMAKE_INSTALL_DATADIR}/applications"
    )
    install(FILES share/crawlband.svg
        DESTINATION "${CMAKE_INSTALL_DATADIR}/icons/hicolor/scalable/apps"
    )
    install(FILES COPYING
        DESTINATION "${CMAKE_INSTALL_DATADIR}/licenses/${CRAWLBAND_PACKAGE}"
    )
endif()

# ----------------------------------------------------------------------------
# Summary
# ----------------------------------------------------------------------------
message(STATUS "")
message(STATUS "CrawlBand ${CRAWLBAND_VERSION_STR} configuration:")
message(STATUS "  Build type:        ${CMAKE_BUILD_TYPE}")
message(STATUS "  In-place mode:     ${ENABLE_NO_INSTALL} (lib=${DEFAULT_LIB_PATH})")
message(STATUS "  Private user dirs: ${USE_PRIVATE_PATHS}")
message(STATUS "  SDL2 frontend:     ${USE_SDL2} (libpng=${HAVE_LIBPNG})")
message(STATUS "  Curses frontend:   ${USE_GCU}")
message(STATUS "  X11 frontend:      ${USE_X11}")
message(STATUS "  32-color palette:  ${ENABLE_XTRA_COLOURS}")
message(STATUS "  Sanitizers:        ${ENABLE_SANITIZERS}")
message(STATUS "")
