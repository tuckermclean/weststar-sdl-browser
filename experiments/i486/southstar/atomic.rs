// SPDX-License-Identifier: GPL-3.0-or-later
// 486 lacks CMPXCHG8B. Serialize 64-bit counters via a mutex rather than
// advertising unsupported hardware atomics. Ordering is strengthened to lock
// acquire/release; S01 uses only counters, not a general atomic memory API.
use std::sync::{Mutex,MutexGuard,PoisonError,atomic::Ordering};
macro_rules! counter {
    ($name:ident,$ty:ty) => {
        #[derive(Debug,Default)]
        pub struct $name(Mutex<$ty>);
        impl $name {
            pub const fn new(v:$ty)->Self{Self(Mutex::new(v))}
            fn lock(&self)->MutexGuard<'_,$ty>{self.0.lock().unwrap_or_else(PoisonError::into_inner)}
            pub fn load(&self,_:Ordering)->$ty{*self.lock()}
            pub fn store(&self,v:$ty,_:Ordering){*self.lock()=v;}
            pub fn swap(&self,v:$ty,_:Ordering)->$ty{std::mem::replace(&mut *self.lock(),v)}
            pub fn fetch_add(&self,v:$ty,_:Ordering)->$ty{let mut x=self.lock();let prev=*x;*x=x.wrapping_add(v);prev}
            pub fn fetch_sub(&self,v:$ty,_:Ordering)->$ty{let mut x=self.lock();let prev=*x;*x=x.wrapping_sub(v);prev}
            pub fn fetch_or(&self,v:$ty,_:Ordering)->$ty{let mut x=self.lock();let prev=*x;*x|=v;prev}
            pub fn fetch_and(&self,v:$ty,_:Ordering)->$ty{let mut x=self.lock();let prev=*x;*x&=v;prev}
            pub fn fetch_xor(&self,v:$ty,_:Ordering)->$ty{let mut x=self.lock();let prev=*x;*x^=v;prev}
            pub fn compare_exchange(&self,expected:$ty,new:$ty,_:Ordering,_:Ordering)->Result<$ty,$ty>{
                let mut x=self.lock();if *x==expected { *x=new;Ok(expected) }else{Err(*x)}
            }
            pub fn compare_exchange_weak(&self,e:$ty,n:$ty,s:Ordering,f:Ordering)->Result<$ty,$ty>{self.compare_exchange(e,n,s,f)}
            pub fn fetch_update<F:FnMut($ty)->Option<$ty>>(&self,_:Ordering,_:Ordering,mut f:F)->Result<$ty,$ty>{
                let mut x=self.lock();let prev=*x;if let Some(v)=f(prev){*x=v;Ok(prev)}else{Err(prev)}
            }
            pub fn get_mut(&mut self)->&mut $ty{self.0.get_mut().unwrap_or_else(PoisonError::into_inner)}
            pub fn into_inner(self)->$ty{self.0.into_inner().unwrap_or_else(PoisonError::into_inner)}
        }
    }
}
counter!(AtomicU64,u64);
counter!(AtomicI64,i64);
