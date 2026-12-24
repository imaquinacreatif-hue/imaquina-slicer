"""Prepare comparison alongside inference for the same already head-masked frame.
Never extend freshness deadlines, replace timestamps or alter detector results.
"""
from concurrent.futures import ThreadPoolExecutor
import time
import bed_context,fault_context

def analyze(b,p,original_jpeg,masked_jpeg,r,stamp,job,work_volume,infer):
 evidence=fault_context.volume_evidence(p,r,original_jpeg,stamp,work_volume)
 def compare():
  start=time.monotonic()
  try:context=fault_context.prepare(b,p,r,original_jpeg,stamp,job,work_volume_evidence=evidence)
  except Exception:context=dict(ready=False,status='comparison-error',message='Comparación no disponible; revisa el diagnóstico',geometryVerified=False)
  return context,(time.monotonic()-start)*1000
 # Head recognition/exclusions have finished in creator_inference.run before
 # this callback. Both tasks use identical frozen input and printer settings.
 with ThreadPoolExecutor(max_workers=1,thread_name_prefix='imaquina-frame-context') as pool:
  future=pool.submit(compare);start=time.monotonic()
  # Reserve completion time inside the existing two-second frame lifetime.
  # The base model is unchanged; optional detail passes must fit the same frame.
  timing={};remaining=max(0,stamp+2-time.time()-.10)
  inference_profile=dict(p,_inferenceDeadlineMonotonic=time.monotonic()+remaining,_inferenceTiming=timing)
  confidence=infer(b,inference_profile,bed_context.mask(masked_jpeg,work_volume))
  inference_ms=(time.monotonic()-start)*1000;context,comparison_ms=future.result()
 context=fault_context.expire(context,r,stamp)
 context.update(primaryInferenceMs=round(inference_ms,2),comparisonMs=round(comparison_ms,2))
 context['inferenceBudget']=timing
 return confidence,context
