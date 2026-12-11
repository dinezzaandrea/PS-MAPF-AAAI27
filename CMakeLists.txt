cmake_minimum_required(VERSION 3.18)
project(PS_MAPF LANGUAGES CXX)

find_package(ortools CONFIG REQUIRED)
find_package(nlohmann_json CONFIG REQUIRED)
find_package(Threads REQUIRED)

add_executable(mapf_solver opt/src/ps_mapf/solvers/solver.cpp)
target_compile_features(mapf_solver PRIVATE cxx_std_17)
target_link_libraries(mapf_solver PRIVATE ortools::ortools nlohmann_json::nlohmann_json Threads::Threads)
# The Python runner expects build/mapf_solver (or mapf_solver.exe on Windows).
set_target_properties(mapf_solver PROPERTIES RUNTIME_OUTPUT_DIRECTORY "${CMAKE_BINARY_DIR}")
foreach(config DEBUG RELEASE RELWITHDEBINFO MINSIZEREL)
    set_target_properties(mapf_solver PROPERTIES RUNTIME_OUTPUT_DIRECTORY_${config} "${CMAKE_BINARY_DIR}")
endforeach()
