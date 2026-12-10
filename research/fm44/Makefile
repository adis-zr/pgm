all: kernel.so split_kernel.so
kernel.so: kernel.cpp
	$(CXX) -std=c++17 -O3 -fno-fast-math -ffp-contract=off -fPIC -shared -o $@ $<
split_kernel.so: split.cpp
	$(CXX) -std=c++17 -O3 -march=native -fno-fast-math -ffp-contract=off -fPIC -shared -o $@ $<
