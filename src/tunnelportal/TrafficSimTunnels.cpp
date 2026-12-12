#include "TrafficSimTunnels.h"

#include "GameAccess.h"
#include "GameAddresses.h"
#include "Logger.h"
#include "Patching.h"
#include "cISC4TrafficSimulator.h"
#include "cISC4NetworkOccupant.h"
#include "cISC4Occupant.h"
#include "cS3DVector3.h"
#include "cIGZUnknown.h"
#include "cRZAutoRefCount.h"

#include <cfloat>
#include <cstdint>

namespace TunnelPortal::TrafficSimTunnels
{
	namespace
	{
		namespace Game = TunnelPortal::Game;
		namespace Field = TunnelPortal::Game::Field;
		namespace Site = TunnelPortal::Game::Site;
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

	void FixMultiNetworkCosts(
		cISC4TrafficSimulator* trafficSimulator,
		const Endpoint& endpoint,
		cIGZUnknown* tunnel)
	{
		const Raw::TunnelMap* const map = GetMap(trafficSimulator);
		cRZAutoRefCount<cISC4NetworkOccupant> occupant;
		if (!IsUsableMap(map)
			|| !tunnel
			|| !tunnel->QueryInterface(GZIID_cISC4NetworkOccupant, occupant.AsPPVoid())
			|| !occupant)
		{
			return;
		}

		const uint16_t key = PackedCellKey(endpoint.x, endpoint.z);
		const uintptr_t bucketCount = static_cast<uintptr_t>(map->end - map->start);
		Raw::TunnelMapNode* node = map->start[key % bucketCount];
		while (node && node->key != key)
		{
			node = node->next;
		}
		if (!node)
		{
			return;
		}

		// value[1..9] hold the cost per travel mode, value[10] the network type.
		float* const costs = reinterpret_cast<float*>(&node->value[1]);
		const uint32_t recordType = node->value[10] & 0xFFFF;
		if (recordType >= Game::kNetworkTypeCount)
		{
			return;
		}

		// DoTunnelChanged gives each cost as length times the inverse speed
		// on the record's network type. Get the length back from a mode that
		// can use that type.
		float scaledLength = 0.0f;
		for (size_t mode = 0; mode < Game::kTravelModeCount; ++mode)
		{
			const float inverse = Game::InverseMaximumSpeed[mode][recordType];
			if (inverse < FLT_MAX && inverse > 0.0f)
			{
				scaledLength = costs[mode] / inverse;
				break;
			}
		}
		if (scaledLength <= 0.0f)
		{
			return;
		}

		// A portal on a dual-network tile (tram in avenue) has one record with
		// one network type. A mode with no speed on that type takes the speed
		// of another network of the portal.
		for (size_t mode = 1; mode < Game::kTravelModeCount; ++mode)
		{
			if (Game::InverseMaximumSpeed[mode][recordType] < FLT_MAX)
			{
				continue;
			}
			for (uint32_t type = 0; type < Game::kNetworkTypeCount; ++type)
			{
				const float inverse = Game::InverseMaximumSpeed[mode][type];
				if (inverse < FLT_MAX
					&& occupant->IsOfType(static_cast<cISC4NetworkOccupant::eNetworkType>(type)))
				{
					costs[mode] = scaledLength * inverse;
					break;
				}
			}
		}
	}

	namespace
	{
		// Replaces the call to DoTunnelChanged for an inserted or removed tunnel
		// occupant. The game sends that message after the placement, and the
		// call writes the record again without the costs of the other networks.
		void __fastcall Hook_DoMessageTunnelChanged(
			cISC4TrafficSimulator* trafficSimulator,
			void*,
			cIGZUnknown* tunnel,
			bool added)
		{
			Game::DoTunnelChanged(trafficSimulator, tunnel, added);

			cRZAutoRefCount<cISC4NetworkOccupant> occupant;
			cS3DVector3 position;
			if (!added
				|| !tunnel
				|| !tunnel->QueryInterface(GZIID_cISC4NetworkOccupant, occupant.AsPPVoid())
				|| !occupant
				|| !occupant->AsOccupant()
				|| !occupant->AsOccupant()->GetPosition(&position))
			{
				return;
			}
			Endpoint endpoint;
			endpoint.x = static_cast<uint32_t>(position.fX / 16.0f);
			endpoint.z = static_cast<uint32_t>(position.fZ / 16.0f);
			FixMultiNetworkCosts(trafficSimulator, endpoint, tunnel);
		}
	}

	void InstallHooks()
	{
		const uint32_t hookRel =
			reinterpret_cast<uint32_t>(&Hook_DoMessageTunnelChanged)
				- (Site::kTrafficSimDoMessageTunnelChangedCall + 5);
		Patching::PatchImmediate32(
			Site::kTrafficSimDoMessageTunnelChangedCall + 1,
			Site::kTrafficSimDoMessageTunnelChangedCallRel,
			hookRel);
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
		FixMultiNetworkCosts(trafficSimulator, first, firstTunnel);
		FixMultiNetworkCosts(trafficSimulator, second, secondTunnel);

		// The game rebuilds each cell from the tunnel map, which now holds the pair.
		Game::DoConnectionsChanged(trafficSimulator, first.x, first.z, first.x, first.z);
		Game::DoConnectionsChanged(trafficSimulator, second.x, second.z, second.x, second.z);
	}
}
