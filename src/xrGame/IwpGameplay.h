#pragma once

#include <atomic>

namespace IwpGameplay
{
	inline constexpr const char* DiscordStatus = "Improved Weapon Pack - EMISSION";
	inline bool Tracers = true;
	inline bool BodyMarks = true;
	inline bool Breath = true;
	inline bool HoldSprint = false;
	inline bool Suppression = true;
	inline u32 Collision = 0;
	inline u32 Reticle = 0;
	inline u32 AimMode = 0;

	// Bullet callbacks can run off-thread. Apply the impulse on the camera thread.
	inline std::atomic<u32> NearMiss = 0;
	inline float BreathWeight = 0.f;
}
