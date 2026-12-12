#include "TrafficSimTunnels.h"

#include "GameAccess.h"
#include "GameAddresses.h"
#include "Logger.h"
#include "cISC4TrafficSimulator.h"
#include "cIGZUnknown.h"

#include <cstdint>

namespace TunnelPortal::TrafficSimTunnels
{
	namespace
	{
		namespace Game = TunnelPortal::Game;
		namespace Field = TunnelPortal::Game::Field;
	}

	const Raw::TunnelMap* GetMap(cISC4TrafficSimulator* trafficSimulator)
	{
		return trafficSimulator
			? reinterpret_cast<const Raw::TunnelMap*>(
				reinterpret_cast<const uint8_t*>(trafficSimulator) + Field::kTrafficSimTunnelMap)
			: nullptr;
	}

	bool IsUsableMap(const Raw::TunnelMap* map)
	{
		if (!map || !map->start || !map->end || map->end < map->start)
		{
			return false;
		}

		const uintptr_t bucketCount = static_cast<uintptr_t>(map->end - map->start);
		return bucketCount > 0 && bucketCount <= Raw::kMaxTunnelMapBuckets;
	}

	uint16_t PackedCellKey(uint32_t x, uint32_t z)
	{
		return static_cast<uint16_t>(((x & 0xff) << 8) | (z & 0xff));
	}

	void NotifyLinkedTunnels(
		const Endpoint& first,
		const Endpoint& second,
		cIGZUnknown* firstTunnel,
		cIGZUnknown* secondTunnel)
	{
		cISC4TrafficSimulator* const trafficSimulator = GameAccess::GetTrafficSimulator();

		if (!trafficSimulator)
		{
			Logger::GetInstance().WriteLine(LogLevel::Error, "TunnelPortalTool: cannot notify traffic simulator, no traffic simulator is available.");
			return;
		}

		Game::DoTunnelChanged(trafficSimulator, firstTunnel, true);
		Game::DoTunnelChanged(trafficSimulator, secondTunnel, true);

		// The game rebuilds each cell from the tunnel map, which now holds the pair.
		Game::DoConnectionsChanged(trafficSimulator, first.x, first.z, first.x, first.z);
		Game::DoConnectionsChanged(trafficSimulator, second.x, second.z, second.x, second.z);
	}
}
