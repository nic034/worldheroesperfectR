-- Read-only identity samples for the compact 8 MiB WHPR program.
-- The reference contains word-swapped ROM bytes (little-endian file words).
-- These seven-word fingerprints identify a sampled window, not every byte.
-- A bank selected and left between frame samples is not covered.  In MAME
-- 0.276 a write tap runs BEFORE the underlying write handler, so the caller
-- must sample after execution, not compare a new request inside its tap.
--
-- Contract: call sample(last_request) once per armed frame, with nil whenever
-- reset, remapping or a noncanonical bank access invalidates the last request.
-- reset() suspends reads until a new valid canonical request is supplied.
-- The caller records the RESET/TAP_GAP boundary; paused frames are not proof.
-- emit(code, details) adds the caller's CPU/time context.  This module never
-- writes emulated memory, selects banks or treats DMACT as mapping evidence.
return function(H, emit, counts, reference_path)
  local SIZE, BANK_SIZE = 0x800000, 0x100000
  local bank_offsets = {0, 0x1010, 0x4220a, 0x64fc0, 0xfa920, 0xfb32a, 0xfeb48}
  local fixed_offsets = {0x80, 0x100, 0x1010, 0x4d76c, 0x64fc0, 0xfa920, 0xffffe}
  for _, name in ipairs({'bank_window_samples', 'bank_window_resolved',
    'bank_window_compared', 'bank_window_unknown', 'bank_window_mismatches',
    'bank_window_paused_frames',
    'fixed_window_samples', 'fixed_window_mismatches'}) do
    counts[name] = counts[name] or 0
  end

  local signatures, fixed_values = {}, {}
  local reference_error, reference_reported, last_frame, last_observation
  local paused, last_pause_frame, last_resume_frame, last_sample_frame = false, nil, nil, nil
  local finished = false
  local ok, why = pcall(function()
    assert(type(reference_path) == 'string' and reference_path ~= '', 'missing bank reference path')
    local file, problem = io.open(reference_path, 'rb')
    assert(file, 'cannot open bank reference: ' .. tostring(problem))
    local program, read_problem = file:read(SIZE + 1)
    local closed, close_problem = file:close()
    assert(program, 'cannot read bank reference: ' .. tostring(read_problem))
    assert(closed, 'cannot close bank reference: ' .. tostring(close_problem))
    assert(#program == SIZE, 'bank reference must contain exactly 8 MiB of word-swapped bytes')
    for selector = 0, 6 do
      local words = {}
      for _, offset in ipairs(bank_offsets) do
        local value = string.unpack('<I2', program, (selector + 1) * BANK_SIZE + offset + 1)
        words[#words + 1] = string.pack('>I2', value)
      end
      local key = table.concat(words)
      assert(signatures[key] == nil, string.format(
        'ambiguous bank reference fingerprints: selectors %s and %d', tostring(signatures[key]), selector))
      signatures[key] = selector
    end
    for _, offset in ipairs(fixed_offsets) do
      fixed_values[offset] = string.unpack('<I2', program, offset + 1)
    end
  end)
  if not ok then reference_error = tostring(why):sub(1, 600) end

  local function report_reference_error()
    if reference_error and not reference_reported then
      reference_reported = true
      emit('OBSERVER_ERROR', {where='bank_reference', reason=reference_error})
    end
  end

  local function valid_request(last_request)
    return type(last_request) == 'number' and last_request % 1 == 0
      and last_request >= 0 and last_request <= 6 and last_request or nil
  end

  local function take_sample(last_request)
    local words, printable = {}, {}
    for _, offset in ipairs(bank_offsets) do
      local value = H.mem:read_u16(0x200000 + offset)
      words[#words + 1] = string.pack('>I2', value)
      printable[#printable + 1] = string.format('%04x', value)
    end
    counts.bank_window_samples = counts.bank_window_samples + 1
    local actual = signatures[table.concat(words)]
    local requested = valid_request(last_request)
    local observation = {status=actual ~= nil and 'RESOLVED' or 'UNKNOWN', selector=actual}
    local details = {actual_selector=actual, requested_selector=requested,
      fingerprint=table.concat(printable, ':'), sampled_words=#bank_offsets}
    if actual == nil then
      counts.bank_window_unknown = counts.bank_window_unknown + 1
      counts.bank_window_mismatches = counts.bank_window_mismatches + 1
      details.reason, details.actual_status = 'unknown_window', 'UNKNOWN'
      emit('BANK_WINDOW_MISMATCH', details)
    else
      counts.bank_window_resolved = counts.bank_window_resolved + 1
      if requested ~= nil then
        counts.bank_window_compared = counts.bank_window_compared + 1
        if actual ~= requested then
          counts.bank_window_mismatches = counts.bank_window_mismatches + 1
          details.reason = 'requested_window_not_mapped'
          emit('BANK_WINDOW_MISMATCH', details)
        end
      end
    end

    -- Exclude the BIOS/cart vector overlay at 0x000000..0x00007f.
    local mismatch
    for _, address in ipairs(fixed_offsets) do
      local value = H.mem:read_u16(address)
      if value ~= fixed_values[address] and not mismatch then
        mismatch = {address=address, expected=fixed_values[address], actual=value,
          reason='fixed_word_changed', sampled_words=#fixed_offsets}
      end
    end
    counts.fixed_window_samples = counts.fixed_window_samples + 1
    if mismatch then
      counts.fixed_window_mismatches = counts.fixed_window_mismatches + 1
      emit('FIXED_WINDOW_MISMATCH', mismatch)
    end
    return observation
  end

  local function sample(last_request)
    if finished then return end
    if reference_error then report_reference_error(); return end
    local frame = H.frame()
    if frame == last_frame then return last_observation end
    if last_frame and frame < last_frame then
      emit('OBSERVER_ERROR', {where='bank_sample', reason='frame moved backwards', previous_frame=last_frame})
      return
    end
    last_frame = frame
    if paused then
      if valid_request(last_request) == nil then
        counts.bank_window_paused_frames = counts.bank_window_paused_frames + 1
        last_observation = {status='PAUSED'}
        return last_observation
      end
      paused, last_resume_frame = false, frame
    end
    local sampled, result = pcall(take_sample, last_request)
    if sampled then last_observation, last_sample_frame = result, frame; return result end
    last_observation = nil
    emit('OBSERVER_ERROR', {where='bank_sample', reason=tostring(result):sub(1, 600)})
  end

  local function reset()
    if finished then return end
    -- The caller owns last_request and must clear it.  Preserve cumulative
    -- counters and the frame guard: a reset cannot manufacture another frame.
    last_observation, paused, last_pause_frame = nil, true, H.frame()
  end

  local function finish()
    finished = true
    return {reference_ok=reference_error == nil, reference_size=SIZE,
      bank_words_per_sample=#bank_offsets, fixed_words_per_sample=#fixed_offsets,
      scope='frame samples only; no full ROM integrity or between-frame bank coverage',
      paused=paused, last_pause_frame=last_pause_frame, last_resume_frame=last_resume_frame,
      last_sample_frame=last_sample_frame,
      last_selector=last_observation and last_observation.selector or nil}
  end

  return {sample=sample, reset=reset, finish=finish}
end
