# Times Geodessa's C++; see ../README.md. Builds the C++ that
# `temper build -b cpp` generates at the repo's top, with Geodessa's own
# CMake project, optimized:
#
#     cmake -B build -DCMAKE_BUILD_TYPE=Release && cmake --build build --target bench -j 2
#     ./build/bench INPUTS SAMPLE_SECONDS SAMPLES

cmake_minimum_required(VERSION 3.16)
project(geodessa_bench CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
if(NOT CMAKE_BUILD_TYPE)
  set(CMAKE_BUILD_TYPE Release)
endif()

add_subdirectory(../../temper.out/cpp/geodessa geodessa)

add_executable(bench bench.cpp)
target_link_libraries(bench PRIVATE geodessa)
