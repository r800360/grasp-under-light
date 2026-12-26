using System;
using System.Collections.Generic;
using Hazel;

namespace LightLab
{
    // Playback only. Each frame contains the measured joint state of an
    // independent MuJoCo rollout, including post-contact servo deflection.
    public class ContactReplay : Entity
    {
        [Tooltip("Time multiplier. At 0.5 each action lasts 5.2 seconds.")]
        public float PlaybackSpeed = 0.5f;
        private readonly List<(Entity part, Vector3 local, int group)> parts = new();
        private int clip = 0;
        private float seconds = 0;
        private bool paused = false;

        protected override void OnCreate()
        {
            foreach (var item in StateTable.Geometry)
                parts.Add((FindEntityByTag(item.name), item.offset, item.group));
            Apply();
        }

        private void Change(int index)
        {
            seconds = 0;
            clip = index;
        }

        protected override void OnUpdate(float dt)
        {
            if (Input.IsKeyPressed(KeyCode.Space)) paused = !paused;
            if (Input.IsKeyPressed(KeyCode.D1)) Change(0);
            if (Input.IsKeyPressed(KeyCode.D2)) Change(1);
            if (Input.IsKeyPressed(KeyCode.D3)) Change(2);
            if (Input.IsKeyPressed(KeyCode.D4)) Change(3);
            if (Input.IsKeyPressed(KeyCode.R)) Change(clip);
            if (!paused) seconds += dt * Math.Clamp(PlaybackSpeed, .05f, 2f);
            if (seconds > 3.25f) Change((clip + 1) % StateTable.Clips.Length);
            Apply();
        }

        private void Apply()
        {
            float[] data = StateTable.Clips[clip];
            int i = Math.Min((int)(seconds * 100f), data.Length / 5 - 1) * 5;
            float travel = data[i], x = data[i+1], z = data[i+2];
            foreach (var (part, offset, group) in parts)
            {
                Vector3 shift = group switch
                {
                    0 => new Vector3(0, 0, travel),
                    1 => new Vector3(StateTable.Handles[clip], 0, travel),
                    2 => new Vector3(x, 0, z),
                    3 => new Vector3(x - data[i+3], 0, z),
                    4 => new Vector3(x + data[i+4], 0, z),
                    _ => new Vector3(0, 0, 0)
                };
                part.Translation = offset + shift;
            }
        }
    }
}
