/* Something of each kind a debugger must describe, small enough to read in a dump. */
#include <stddef.h>

enum colour { RED, GREEN = 7, BLUE = -3 };
union word { unsigned u; float f; unsigned char b[4]; };
struct node { struct node *next; enum colour colour : 4; unsigned wide : 20; union word w; double table[3][5]; };
typedef int (*visit)(const struct node *, void *);

static int count;
_Thread_local long per_thread = 5;
const char *const greeting = "shapes";

static inline int weigh(const struct node *n, int by) {
    int total = 0;
    for (size_t i = 0; i < 3; i++)
        for (size_t j = 0; j < 5; j++)
            total += (int)(n->table[i][j] * by);
    return total;
}

int walk(const struct node *n, visit f, void *with) {
    for (; n; n = n->next) {
        int seen = weigh(n, 1 + count) + weigh(n, 2);
        if (seen > 3 && f(n, with)) return seen;
        count++;
    }
    return 0;
}

static int stop(const struct node *n, void *with) { return n->colour == *(enum colour *)with; }

int main(int argc, char **argv) {
    struct node last = { NULL, GREEN, 9, { .f = 1.5f }, { { 1, 2 }, { 3 } } }, first = { &last, RED, 1, { 0 }, { { 0 } } };
    enum colour want = GREEN;
    return walk(&first, stop, &want) + (int)per_thread - argc - (argv[0][0] != greeting[0]) == 0;
}
