CXX := g++
CXXFLAGS := -std=c++20 -O2 -Wall -Wextra -Wpedantic -pthread
LDFLAGS := -pthread

TARGET := minijudge
SRCS := src/main.cpp src/cli.cpp src/csv_io.cpp src/counter.cpp src/engine.cpp
HDRS := src/types.hpp src/cli.hpp src/csv_io.hpp src/counter.hpp \
        src/event_logger.hpp src/bounded_queue.hpp src/resource_manager.hpp \
        src/scoreboard.hpp src/engine.hpp
OBJS := $(SRCS:.cpp=.o)

.PHONY: all clean test experiments

all: $(TARGET)

$(TARGET): $(OBJS)
	$(CXX) $(CXXFLAGS) -o $@ $(OBJS) $(LDFLAGS)

src/%.o: src/%.cpp $(HDRS)
	$(CXX) $(CXXFLAGS) -c $< -o $@

test: $(TARGET)
	python3 scripts/verify.py

experiments: $(TARGET)
	python3 scripts/run_experiments.py

clean:
	rm -f $(OBJS) $(TARGET)
