
To run the files, make sure to pip install -e from the root folder. You might also need to build/compiile the C++ files in the build directory.

instance.py defines the PS-MAPF class

generator.py generates random grids given the desired parameters from main.py. It also generates the whole test suite of 10 feasible instances and returns that to main.py.

main.py then passes these instances one by one as a temporary .JSON file to the solvers, which will return the makespan, solved status, and runtime for that instance. main.py will then write this information to a CSV file.

main.py calls lower.py to calculate a lower bound for the instance, then passes this information and the instance to sat.py or solver.cpp

sat.py and solver.cpp do the same thing but solver.cpp is in C++. It is a bit easier to understand sat.py, so maybe just read that one to understand how it works. At the moment, the program uses solver.cpp, hence the need to write to JSON files.

feasibility.py and upper.py ideally check feasibility of an instance and also compute an upper bound. Feel free to edit these to include the well posed code.
