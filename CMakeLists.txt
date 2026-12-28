# SPDX-License-Identifier: GPL-3.0-or-later
# ChatGuard Stage 1 moderation core. Works stand-alone or via add_subdirectory().

cmake_minimum_required(VERSION 3.21)

if(CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
    project(chatguard_moderation LANGUAGES CXX)
    set(CMAKE_AUTOMOC ON)
    enable_testing()
endif()

find_package(Qt6 6.12.0 EXACT REQUIRED COMPONENTS Core Test Qml Quick)

option(CHATGUARD_ENABLE_STAGE2 "Build optional INT8 ONNX Stage 2 classifier" OFF)
# Standalone builds default to building the test; in-tree builds follow the root.
if(DEFINED MOODBOOST_BUILD_TESTS)
    set(_chatguard_tests_default ${MOODBOOST_BUILD_TESTS})
else()
    set(_chatguard_tests_default ON)
endif()
option(CHATGUARD_BUILD_TESTS "Build tst_moderation" ${_chatguard_tests_default})

# Shared size policy (function/data sections + linker dead-strip, hidden
# visibility) when building inside the Moodboost tree; a stand-alone copy of
# this directory simply skips it.
if(NOT COMMAND moodboost_apply_size_policy
        AND EXISTS "${CMAKE_CURRENT_SOURCE_DIR}/../cmake/MoodboostCompiler.cmake")
    include("${CMAKE_CURRENT_SOURCE_DIR}/../cmake/MoodboostCompiler.cmake")
endif()


function(chatguard_harden_target target)
    target_compile_features(${target} PUBLIC cxx_std_23)
    set_target_properties(${target} PROPERTIES
        CXX_STANDARD 23
        CXX_STANDARD_REQUIRED ON
        CXX_EXTENSIONS OFF
    )
    target_compile_definitions(${target} PRIVATE
        QT_DISABLE_DEPRECATED_UP_TO=0x060C00
    )
    if(COMMAND moodboost_apply_size_policy)
        moodboost_apply_size_policy(${target})
    endif()
    # Never the legacy QT_DISABLE_DEPRECATED_*_WARNINGS or *_BEFORE switches.
    if(MSVC)
        target_compile_options(${target} PRIVATE "$<$<COMPILE_LANGUAGE:CXX>:/we4996>")
    else()
        target_compile_options(${target} PRIVATE
            "$<$<COMPILE_LANGUAGE:CXX>:-Werror=deprecated-declarations>"
        )
    endif()
    if(MOODBOOST_ENABLE_PCH)
        get_target_property(_cg_type ${target} TYPE)
        if(NOT _cg_type STREQUAL "OBJECT_LIBRARY")
            target_precompile_headers(${target} PRIVATE
                <QObject>
                <QString>
                <QVector>
            )
        endif()
    endif()
endfunction()

add_library(chatguard_moderation STATIC
    core/Types.h
    core/Normalizer.h
    core/Normalizer.cpp
    core/FastRules.h
    core/FastRules.cpp
    core/ContactInfoGuard.h
    core/ContactInfoGuard.cpp
    core/Stage1LinearModel.h
    core/Stage1LinearModel.cpp
    core/Stage2OnnxModel.h
    core/Stage2OnnxModel.cpp
    core/ModerationEngine.h
    core/ModerationEngine.cpp
)
add_library(Moodboost::ChatGuard ALIAS chatguard_moderation)
# PIC: linked into the SHARED moodboost_qml_module. AUTOMOC OFF: the core
# headers declare no Q_OBJECT (only qml/ChatModerator.h does, compiled by
# the QML module).
set_target_properties(chatguard_moderation PROPERTIES
    POSITION_INDEPENDENT_CODE ON AUTOMOC OFF)
chatguard_harden_target(chatguard_moderation)
target_include_directories(chatguard_moderation PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}")
target_link_libraries(chatguard_moderation PUBLIC Qt6::Core)
target_compile_definitions(chatguard_moderation PUBLIC
    CHATGUARD_ENABLE_STAGE2=$<BOOL:${CHATGUARD_ENABLE_STAGE2}>
)

if(CHATGUARD_ENABLE_STAGE2)
    find_path(ONNXRUNTIME_INCLUDE_DIR onnxruntime_cxx_api.h REQUIRED)
    find_library(ONNXRUNTIME_LIBRARY onnxruntime REQUIRED)
    target_include_directories(chatguard_moderation PRIVATE "${ONNXRUNTIME_INCLUDE_DIR}")
    # PRIVATE to match the include dir: no public header includes ONNX
    # Runtime; static-library PRIVATE still propagates as link-only.
    target_link_libraries(chatguard_moderation PRIVATE "${ONNXRUNTIME_LIBRARY}")
endif()

# Bundle assets/chatguard_stage1.bin as :/moderation/chatguard_stage1.bin.
add_library(chatguard_resources OBJECT)
set_target_properties(chatguard_resources PROPERTIES
    POSITION_INDEPENDENT_CODE ON AUTOMOC OFF)
chatguard_harden_target(chatguard_resources)
target_link_libraries(chatguard_resources PRIVATE Qt6::Core)
# rcc default threshold (70) only compresses when >70% is saved, so the
# 1,280,056 B Stage 1 asset was embedded raw. --threshold 10 stores it
# zstd-compressed (measured 898,290 B); Qt decompresses transparently.
qt_add_resources(chatguard_resources "chatguard_assets"
    PREFIX "/moderation"
    BASE "assets"
    OPTIONS --threshold 10
    FILES
        assets/chatguard_stage1.bin
)
target_sources(chatguard_moderation INTERFACE $<TARGET_OBJECTS:chatguard_resources>)


# QML adapter owned by the moderation module; compiled into the Moodboost QML
# module so QML_ELEMENT registration participates in its type registry.
if(NOT CMAKE_CURRENT_SOURCE_DIR STREQUAL CMAKE_SOURCE_DIR)
    set(CHATGUARD_QML_SOURCES
        "${CMAKE_CURRENT_SOURCE_DIR}/qml/ChatModerator.h"
        "${CMAKE_CURRENT_SOURCE_DIR}/qml/ChatModerator.cpp"
        PARENT_SCOPE
    )
    set(CHATGUARD_QML_FILES
        "${CMAKE_CURRENT_SOURCE_DIR}/qml/ModerationBanner.qml"
        PARENT_SCOPE
    )
endif()
add_library(chatguard_qml INTERFACE)
add_library(Moodboost::ChatGuardQml ALIAS chatguard_qml)
target_include_directories(chatguard_qml INTERFACE "${CMAKE_CURRENT_SOURCE_DIR}")
# Qt6::Qml only: ChatModerator.h includes QtQml/qqmlregistration.h, no
# QtQuick header (the QML module links Qt6::Quick itself).
target_link_libraries(chatguard_qml INTERFACE chatguard_moderation Qt6::Qml)

if(CHATGUARD_BUILD_TESTS AND TARGET Qt6::Test)
    add_executable(tst_moderation tests/tst_moderation.cpp)
    set_target_properties(tst_moderation PROPERTIES AUTOMOC ON)
    chatguard_harden_target(tst_moderation)
    target_link_libraries(tst_moderation PRIVATE chatguard_moderation Qt6::Test)
    target_compile_definitions(tst_moderation PRIVATE
        CHATGUARD_ASSET_DIR="${CMAKE_CURRENT_SOURCE_DIR}/assets"
        CHATGUARD_TEST_DIR="${CMAKE_CURRENT_SOURCE_DIR}/tests"
    )
    add_test(NAME tst_moderation COMMAND tst_moderation)
endif()
