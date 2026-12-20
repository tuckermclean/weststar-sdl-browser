"""Generate persistent worker from unchanged M03c 128-row worker."""
from pathlib import Path
import sys
src,dest=sys.argv[1:3]
s=Path(src).read_text()
def replace(a,b):
    global s
    if s.count(a)!=1:raise RuntimeError(f"expected exactly one anchor: {a}")
    s=s.replace(a,b)
stage='m02_mark("release",9);' in s
replace('    if(hx>=0){\n        ns_box_set_hit_viewport', '    CHECK(hx==-1&&hy==-1);\n    if(hx>=0){\n        ns_box_set_hit_viewport')
replace('        ns_paint_set_js(NULL);ns_paint_set_anim(NULL);\n        for(int top=0;top<h;top+=128){',
        '        ns_paint_set_js(NULL);ns_paint_set_anim(NULL);\n        unsigned frame=0;\n        for(;;){\n        for(int top=0;top<h;top+=128){')
end='            gfx_destroy(g);gfx_surface_destroy(surface);\n'
if stage:end+='            m02_mark("band_release",11);\n'
end+='        }\n    }'
new=end[:-5] # preserve completed inner loop; replace outer closing brace
assert new.endswith('        }\n')
if stage:new+='        m02_mark("idle",11);\n'
new+='''        CHECK(printf("IDLE %u %d\\n",frame,scroll)>0);
        CHECK(!fflush(stdout));
        char command[64];CHECK(fgets(command,sizeof command,stdin));
        if(!strcmp(command,"QUIT\\n"))break;
        CHECK(!strncmp(command,"SCROLL ",7));
        char *nl=strchr(command,'\\n');CHECK(nl&&nl[1]==0);*nl=0;
        scroll=num(command+7,0,20000);
        if(scroll>doc_h-h)scroll=doc_h-h;
        CHECK(frame<1000000u);frame++;
        }
    }'''
# existing include already defines strcmp, strchr and num.
replace(end,new)
Path(dest).write_text(s)
