#########
# Setup #
#########

# Specify the minimum version for CMake
cmake_minimum_required(VERSION 3.1.0)

# Message
message(STATUS "ISPD19 DR CUHK")
message(STATUS ${CMAKE_CURRENT_SOURCE_DIR})

# Find includes in the build directories
set(CMAKE_INCLUDE_CURRENT_DIR ON)

# Project's name
project(ispd19dr)

# Set the output folder where your program will be created
set(EXECUTABLE_OUTPUT_PATH ${CMAKE_BINARY_DIR})
set(LIBRARY_OUTPUT_PATH ${CMAKE_BINARY_DIR})

set(CMAKE_CXX_STANDARD 14)

set(PATH_RSYN ${CMAKE_CURRENT_SOURCE_DIR}/../rsyn)
set(PATH_ISPD18 ${CMAKE_CURRENT_SOURCE_DIR})

###################
# Warnings/Errors #
###################

set(CMAKE_CXX_FLAGS  "${CMAKE_CXX_FLAGS} -Werror=return-type")

######################
# Check Dependencies #
######################
set(Boost_USE_STATIC_LIBS ON)
find_package(Boost COMPONENTS filesystem program_options REQUIRED)

###############
# Source Code #
###############
file(GLOB_RECURSE SRC_FILES_RSYN
    ${PATH_RSYN}/src/*.cpp
    ${PATH_RSYN}/src/*.cc
    ${PATH_RSYN}/src/*.c)

file(GLOB_RECURSE SRC_FILES_ISPD18 ${PATH_ISPD18}/*.cpp)

set(SRC_FILES ${SRC_FILES_RSYN} ${SRC_FILES_ISPD18})

# η_hw experiment (D4): cpu_replay reuses every ispd19dr source file except main.cpp,
# swapping in its own main (gpu_bench/cpu_replay_main.cpp) -- see gpu_bench/.
set(PATH_GPU_BENCH ${CMAKE_CURRENT_SOURCE_DIR}/../gpu_bench)
set(SRC_FILES_ISPD18_NOMAIN ${SRC_FILES_ISPD18})
list(REMOVE_ITEM SRC_FILES_ISPD18_NOMAIN ${PATH_ISPD18}/main.cpp)

#################
# Library Paths #
#################
# Need to come before target is created.

if(${CMAKE_SYSTEM_NAME} MATCHES "Linux")
link_directories(${PATH_RSYN}/lib/linux)
endif()

if(${CMAKE_SYSTEM_NAME} MATCHES "Darwin")
link_directories(${PATH_RSYN}/lib/macosx)
endif()

###########
# Targets #
###########

add_executable(ispd19dr ${SRC_FILES})
add_executable(cpu_replay ${SRC_FILES_RSYN} ${SRC_FILES_ISPD18_NOMAIN} ${PATH_GPU_BENCH}/cpu_replay_main.cpp)

#######################
# Include Directories #
#######################

include_directories(${PATH_RSYN}/src)
include_directories(${PATH_RSYN}/src/rsyn/export)
include_directories(${PATH_RSYN}/include)
include_directories(${PATH_ISPD18})

#################
# Linker Flags  #
#################

# TODO: set static under release mode only
set_target_properties(ispd19dr PROPERTIES LINK_FLAGS "-static -Wl,--whole-archive -rdynamic -lpthread -Wl,--no-whole-archive")

# Threads
# target_link_libraries(ispd19dr ${CMAKE_THREAD_LIBS_INIT})

# LEF/DEF
target_link_libraries(ispd19dr lef)
target_link_libraries(ispd19dr def)

# Boost
target_include_directories(ispd19dr PUBLIC ${Boost_INCLUDE_DIR})
target_link_libraries(ispd19dr ${Boost_LIBRARIES})

# cpu_replay (η_hw experiment, D4) -- mirrors ispd19dr's linker setup exactly
set_target_properties(cpu_replay PROPERTIES LINK_FLAGS "-static -Wl,--whole-archive -rdynamic -lpthread -Wl,--no-whole-archive")
target_link_libraries(cpu_replay lef)
target_link_libraries(cpu_replay def)
target_include_directories(cpu_replay PUBLIC ${Boost_INCLUDE_DIR})
target_link_libraries(cpu_replay ${Boost_LIBRARIES})
