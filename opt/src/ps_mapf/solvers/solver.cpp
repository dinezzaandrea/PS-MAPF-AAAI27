#include <iostream>
#include <fstream>
#include <string>
#include <vector>
#include <map>
#include <set>
#include <chrono>
#include <thread>
#include <atomic>

// Homebrew nlohmann/json
#include <nlohmann/json.hpp>

// Google OR-Tools
#include "ortools/sat/cp_model.h"
#include "ortools/sat/model.h"

using json = nlohmann::json;
using namespace operations_research::sat;

// Data structure for clean parsing
struct InstanceData {
    std::vector<int> vertices;
    std::set<int> non_stations;
    std::set<int> non_pivots;
    std::set<int> pivots;
    std::set<int> tasked_origins;
    std::set<int> untasked_origins;
    std::map<int, std::vector<int>> closed_nbhds;
};

int main(int argc, char* argv[]) {
    if (argc != 4) {
        std::cerr << "Usage: ./mapf_solver <json_path> <min_t> <timeout_sec>" << std::endl;
        return 1;
    }

    std::string json_path = argv[1];
    int min_t = std::stoi(argv[2]);
    double timeout_sec = std::stod(argv[3]);

    auto total_start_time = std::chrono::high_resolution_clock::now();

    //JSON Parsing
    std::ifstream f(json_path);
    if (!f.is_open()) {
        std::cerr << "Error: Could not open JSON file." << std::endl;
        return 1;
    }
    json inst_dict = json::parse(f);
    InstanceData inst;

    for (auto& v : inst_dict["vertices"]) inst.vertices.push_back(v.get<int>());
    for (auto& v : inst_dict["non_stations"]) inst.non_stations.insert(v.get<int>());
    for (auto& v : inst_dict["non_pivots"]) inst.non_pivots.insert(v.get<int>());
    for (auto& v : inst_dict["pivots"]) inst.pivots.insert(v.get<int>());
    for (auto& v : inst_dict["tasked_origins"]) inst.tasked_origins.insert(v.get<int>());
    for (auto& v : inst_dict["untasked_origins"]) inst.untasked_origins.insert(v.get<int>());

    for (auto& [key, value] : inst_dict["closed_nbhds"].items()) {
        std::vector<int> nbhds;
        for (auto& u : value) nbhds.push_back(u.get<int>());
        inst.closed_nbhds[std::stoi(key)] = nbhds;
    }

    // Global Timeout Thread (Independent of CP-SAT)
    std::atomic<bool> search_done{false};
    std::thread watchdog([&]() {
        while (!search_done) {
            std::this_thread::sleep_for(std::chrono::milliseconds(100));
            auto now = std::chrono::high_resolution_clock::now();
            std::chrono::duration<double> elapsed = now - total_start_time;
            
            // If the whole program exceeds timeout + 1 second buffer, force kill
            if (elapsed.count() > timeout_sec + 1.0) {
                std::cout << "TIMEOUT,-1," << elapsed.count() << std::endl;
                std::exit(0);
            }
        }
    });

    int current_T = min_t;

    //Incremental Loop
    while (true) {
        auto now = std::chrono::high_resolution_clock::now();
        std::chrono::duration<double> elapsed = now - total_start_time;
        double time_left = timeout_sec - elapsed.count();

        if (time_left <= 0) {
            std::cout << "TIMEOUT," << current_T << "," << elapsed.count() << std::endl;
            search_done = true;
            watchdog.join();
            return 0;
        }

        CpModelBuilder cp_model;

        std::map<std::tuple<char, int, int>, BoolVar> node_vars;
        std::map<std::tuple<char, int, int, int>, BoolVar> edge_vars;

        auto get_node_var = [&](char type, int v, int t) {
            auto key = std::make_tuple(type, v, t);
            if (node_vars.find(key) == node_vars.end()) {
                node_vars[key] = cp_model.NewBoolVar();
            }
            return node_vars[key];
        };

        auto get_edge_var = [&](char type, int u, int v, int t) {
            auto key = std::make_tuple(type, u, v, t);
            if (edge_vars.find(key) == edge_vars.end()) {
                edge_vars[key] = cp_model.NewBoolVar();
            }
            return edge_vars[key];
        };

        // Initial States 
        for (int v : inst.vertices) {
            bool is_untasked = (inst.untasked_origins.count(v) > 0);
            bool is_tasked = (inst.tasked_origins.count(v) > 0);
            bool is_pivot = (inst.pivots.count(v) > 0);

            BoolVar xs = get_node_var('S', v, 0);
            BoolVar xp = get_node_var('P', v, 0);

            if (is_untasked) {
                cp_model.AddEquality(xs, 1);
                if (!is_pivot) cp_model.AddEquality(xp, 0);
            } else if (is_tasked) {
                if (is_pivot) {
                    cp_model.AddEquality(xs, 1);
                } else {
                    cp_model.AddEquality(xp, 1);
                    cp_model.AddEquality(xs, 0);
                }
            } else {
                cp_model.AddEquality(xs, 0);
                if (!is_pivot) cp_model.AddEquality(xp, 0);
            }
        }

        // Transitions 
        for (int t = 1; t <= current_T; ++t) {
            
            // Vertex Conflicts
            for (int v : inst.non_pivots) {
                cp_model.AddAtMostOne({get_node_var('P', v, t), get_node_var('S', v, t)});
            }

            // Swapping Conflicts (Derived natively from neighborhoods to prevent missing edges)
            for (auto const& [v, nbhds] : inst.closed_nbhds) {
                for (int u : nbhds) {
                    if (u <= v) continue; // Skip self-loops and avoid processing undirected edges twice
                    
                    std::vector<BoolVar> amo_list = {
                        get_edge_var('S', u, v, t),
                        get_edge_var('S', v, u, t)
                    };

                    if (inst.non_pivots.count(u)) amo_list.push_back(get_edge_var('P', u, v, t));
                    if (inst.non_pivots.count(v)) amo_list.push_back(get_edge_var('P', v, u, t));

                    cp_model.AddAtMostOne(amo_list);
                }
            }

            // Flow Conservation - Non-Pivots
            for (int v : inst.non_pivots) {
                std::vector<BoolVar> p_in;
                for (int u : inst.closed_nbhds.at(v)) {
                    if (inst.non_pivots.count(u)) p_in.push_back(get_edge_var('P', u, v, t));
                }
                p_in.push_back(Not(get_node_var('P', v, t)));
                cp_model.AddExactlyOne(p_in);

                std::vector<BoolVar> p_out;
                for (int u : inst.closed_nbhds.at(v)) {
                    p_out.push_back(get_edge_var('P', v, u, t));
                }
                p_out.push_back(Not(get_node_var('P', v, t - 1)));
                cp_model.AddExactlyOne(p_out);

                std::vector<BoolVar> s_in;
                for (int u : inst.closed_nbhds.at(v)) {
                    s_in.push_back(get_edge_var('S', u, v, t));
                }
                s_in.push_back(Not(get_node_var('S', v, t)));
                cp_model.AddExactlyOne(s_in);
            }

            // Flow Conservation - Station Out (All Vertices)
            for (int v : inst.vertices) {
                std::vector<BoolVar> s_out;
                for (int u : inst.closed_nbhds.at(v)) {
                    s_out.push_back(get_edge_var('S', v, u, t));
                }
                s_out.push_back(Not(get_node_var('S', v, t - 1)));
                cp_model.AddExactlyOne(s_out);
            }

            // Flow Conservation - Pivots
            for (int v : inst.pivots) {
                std::vector<BoolVar> piv_s_in;
                for (int u : inst.closed_nbhds.at(v)) {
                    piv_s_in.push_back(get_edge_var('S', u, v, t));
                    if (inst.non_pivots.count(u)) {
                        piv_s_in.push_back(get_edge_var('P', u, v, t));
                    }
                }
                piv_s_in.push_back(Not(get_node_var('S', v, t)));
                cp_model.AddExactlyOne(piv_s_in);
            }
        }

        //Target States 
        for (int v : inst.non_pivots) {
            cp_model.AddEquality(get_node_var('P', v, current_T), 0);
        }
        for (int v : inst.non_stations) {
            cp_model.AddEquality(get_node_var('S', v, current_T), 0);
        }

        //Solve 
        Model model;
        SatParameters parameters;
        parameters.set_max_time_in_seconds(time_left);
        model.Add(NewSatParameters(parameters));

        const CpSolverResponse response = SolveCpModel(cp_model.Build(), &model);

        now = std::chrono::high_resolution_clock::now();
        elapsed = now - total_start_time;

        if (response.status() == CpSolverStatus::OPTIMAL || response.status() == CpSolverStatus::FEASIBLE) {
            std::cout << "SOLVED," << current_T << "," << elapsed.count() << std::endl;
            search_done = true;
            watchdog.join();
            return 0;
        } else if (response.status() == CpSolverStatus::UNKNOWN) {
            std::cout << "TIMEOUT," << current_T << "," << elapsed.count() << std::endl;
            search_done = true;
            watchdog.join();
            return 0;
        }

        current_T++;
    }

    search_done = true;
    watchdog.join();
    return 0;
}