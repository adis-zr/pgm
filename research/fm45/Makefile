all: kernel45.so
	$(MAKE) -C ../fm44 CXX="$(CXX)"
kernel45.so: kernel45.cpp
	$(CXX) -std=c++17 -O3 -fno-fast-math -ffp-contract=off -fPIC -shared -o $@ $<
