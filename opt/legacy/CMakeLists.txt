cmake_minimum_required(VERSION 3.18)
project(ps_mapf LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# 1. Create the executable target
add_executable(mapf_solver src/ps_mapf/solvers/solver.cpp)

# 2. Silence the Protobuf macros
target_compile_definitions(mapf_solver PRIVATE OR_PROTO_DLL=)

# 3. Add Homebrew headers
target_include_directories(mapf_solver PRIVATE "/opt/homebrew/include")

# 4. Grab raw OR-Tools
find_library(ORTOOLS_RAW_LIB NAMES ortools PATHS "/opt/homebrew/lib" REQUIRED)

# 5. THE FIX: Grab every single Google Abseil library from Homebrew to resolve the missing symbols
file(GLOB ABSL_LIBS "/opt/homebrew/lib/libabsl_*.dylib")

# 6. Link everything together natively
target_link_libraries(mapf_solver PRIVATE ${ORTOOLS_RAW_LIB} ${ABSL_LIBS})