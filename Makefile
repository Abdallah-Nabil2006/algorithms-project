# Build for the TSP study.  All competitors are built with the same compiler and
# the same optimisation flags (-O3, no -march=native so results are portable).
CXX      = g++
CC       = gcc
CXXFLAGS = -O3 -std=c++17 -DNDEBUG -Wall -DHAVE_LEMON -Ithird_party/lemon
CFLAGS   = -O3 -DNDEBUG
LKH_DIR  = third_party/elkai/LKH-3.0.8
LKH_SRC  = $(LKH_DIR)/SRC
LKH_OBJ  = $(filter-out $(LKH_SRC)/OBJ/LKHmain.o $(LKH_SRC)/OBJ/LKHlib.o,$(wildcard $(LKH_SRC)/OBJ/*.o)) \
           $(LKH_SRC)/OBJ/LKHlib.o

all: bin/tspbench bin/lkh_solve

 bin/tspbench: src/tspbench.cpp src/tsplib.h src/local_search.h src/christofides.h | bin
	$(CXX) $(CXXFLAGS) -o $@ src/tspbench.cpp

$(LKH_SRC)/OBJ/LKHlib.o: $(LKH_SRC)/LKHmain.c
	@mkdir -p $(LKH_SRC)/OBJ
	sed 's/^int main(/static int unused_selftest_main(/' $(LKH_SRC)/LKHmain.c > $(LKH_SRC)/LKHlib.c
	$(CC) -O3 -DNDEBUG -I$(LKH_SRC)/INCLUDE -DTWO_LEVEL_TREE -fcommon -c -o $@ $(LKH_SRC)/LKHlib.c

$(LKH_SRC)/OBJ/%.o: $(LKH_SRC)/%.c
	cd $(LKH_SRC) && mkdir -p OBJ && make OBJ/$(notdir $@)

bin/lkh_solve: src/lkh_solve.c $(LKH_SRC)/OBJ/LKHlib.o $(LKH_OBJ) | bin
	$(CC) -O3 -DNDEBUG -I$(LKH_SRC)/INCLUDE -o $@ src/lkh_solve.c $(LKH_OBJ) -lm

bin:
	mkdir -p bin

clean:
	rm -f bin/tspbench bin/lkh_solve

.PHONY: all clean
