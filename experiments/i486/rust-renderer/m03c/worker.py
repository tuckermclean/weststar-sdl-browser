"""Replace only the final paint/output block of the accepted M03b worker."""
from pathlib import Path
import sys
src,dest,band=sys.argv[1:4]
band=int(band)
assert band in (128,64,32)
s=Path(src).read_text()
stage='m02_mark("surface",10);' in s
start='        gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,w,h);'
end='        pixels(surface,w,h);gfx_destroy(g);gfx_surface_destroy(surface);'
assert s.count(start)==s.count(end)==1
a=s.index(start);b=s.index(end,a)+len(end)
old=s[a:b]
assert 'ns_paint_set_device_viewport(0,0,w,h);' in old and 'gfx_translate(g,0,-scroll);' in old
new=f'''        ns_paint_set_js(NULL);ns_paint_set_anim(NULL);
        for(int top=0;top<h;top+={band}){{
            int rows=h-top<{band}?h-top:{band};
'''
if stage:
    new+='            fprintf(stderr,"M03C_BAND top=%d rows=%d bytes=%zu\\n",top,rows,(size_t)w*rows*4);\n'
new+='''            gfx_surface_t *surface=gfx_image_surface_create(GFX_FORMAT_ARGB32,w,rows);
            CHECK(gfx_surface_status(surface)==GFX_STATUS_SUCCESS);
            /* Keep CSS and viewport device coordinates unchanged. Only map
               viewport y=top to backing-store row zero. */
            gfx_surface_set_device_offset(surface,0,-top);
            gfx_t *g=gfx_create(surface);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
            gfx_set_source_rgb(g,1,1,1);gfx_paint(g);
'''
if stage:new+='            m02_mark("surface",10);\n'
new+='''            ns_paint_set_device_viewport(0,0,w,h);
            gfx_translate(g,0,-scroll);
            ns_paint(g,root,NULL);CHECK(gfx_status(g)==GFX_STATUS_SUCCESS);
'''
if stage:new+='            m02_mark("paint",11);\n'
new+='''            if(top==0)CHECK(printf("READY %d %d -\\n",doc_h,scroll)>0);
            pixels(surface,w,rows);
            gfx_destroy(g);gfx_surface_destroy(surface);
'''
if stage:new+='            m02_mark("band_release",11);\n'
new+='        }'
Path(dest).write_text(s[:a]+new+s[b:])
