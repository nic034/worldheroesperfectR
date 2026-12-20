-- Extra ending snapshots for ambiguous narrative frames, while retaining the
-- full Normal/Death Match campaign and native CPU exception oracle.
return function(h)
  local source = debug.getinfo(1, 'S').source:sub(2)
  local directory = source:match('^(.*[/\\])') or ''
  local driver = os.getenv('WHPR_FOLLOWUP_DM') == '1' and
    'campaign_matrix.lua' or 'normal_campaign.lua'
  dofile(directory .. driver)(h)
  local output = assert(os.getenv('WHPR_FOLLOWUP_OUT'), 'follow-up output required')
  local first, taken = 0, {}
  emu.register_frame_done(function()
    local frame = h.frame()
    if first == 0 and h.mem:read_u8(0x10b004) == 7 and
        h.mem:read_u8(0x10b408) == 0 and
        h.mem:read_u8(0x10e216) == 12 then
      first = frame
      print(string.format('WHPR_FOLLOWUP ending_start=%d', frame))
    end
    if first == 0 then return end
    for _, offset in ipairs({800, 1200, 1600, 2000, 2400, 2800}) do
      if frame == first + offset and not taken[offset] then
        taken[offset] = true
        h.m.screens[':screen']:snapshot(string.format('%s/followup-%d.png', output, offset))
        print(string.format('WHPR_FOLLOWUP snapshot=%d frame=%d', offset, frame))
      end
    end
  end)
end
