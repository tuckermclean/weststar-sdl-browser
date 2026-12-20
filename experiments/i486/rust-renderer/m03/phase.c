/* Identical RSS checkpoints to M02; additionally report live style storage. */
#define m02_mark m03_rss_mark
#include "../m02/phase.c"
#undef m02_mark
extern void m03_style_stats(const char *);
void m02_mark(const char *name,unsigned next)
{
    m03_rss_mark(name,next);
    m03_style_stats(name);
}
