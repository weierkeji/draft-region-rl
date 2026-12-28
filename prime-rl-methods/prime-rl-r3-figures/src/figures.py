"""Fixed page order shared by the single-file and modular drafts."""

from codec import codec, pipeline
from diagram import finish
from packed import cp, cp32, grids, movement, prefixes
from sites import allocation, architecture
from transport import bottlenecks, dijkstra, route_map, storage, trees

if __name__ == "__main__":
    architecture()
    allocation()
    codec()
    pipeline(False)
    pipeline(True)
    cp(4)
    cp(8)
    movement()
    cp32()
    grids()
    prefixes()
    storage(False)
    storage(True)
    route_map()
    dijkstra()
    bottlenecks()
    trees()
    finish()
