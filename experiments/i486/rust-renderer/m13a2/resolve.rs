// SPDX-License-Identifier: GPL-3.0-or-later
// Bounded bridge for C's resolver, backed by the already-linked Stele Url.
#[no_mangle]
pub unsafe extern "C" fn m13_resolve(base:*const c_char,href:*const c_char,out:*mut c_char,cap:usize)->i32{
    if href.is_null()||out.is_null()||cap==0{return 0;}
    let Ok(href)=CStr::from_ptr(href).to_str() else{return 0;};
    let resolved=if base.is_null(){href.to_owned()}else{
        let Ok(base)=CStr::from_ptr(base).to_str() else{return 0;};
        Url::new(base).resolve(href).as_str().to_owned()
    };
    if resolved.len()>=cap||resolved.as_bytes().contains(&0){return 0;}
    ptr::copy_nonoverlapping(resolved.as_ptr(),out.cast(),resolved.len());
    *out.add(resolved.len())=0;1
}
