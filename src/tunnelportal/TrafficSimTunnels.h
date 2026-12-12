#pragma once

#include "PortalGeometry.h"
#include "RawLayouts.h"

#include <cstdint>

class cIGZUnknown;
class cISC4TrafficSimulator;

// Access to the traffic simulator's tunnel registry, plus the commit that makes
// a freshly linked portal pair visible to route solving.
namespace TunnelPortal::TrafficSimTunnels
{
	// The tunnel hash map embedded in the simulator, or null.
	const Raw::TunnelMap* GetMap(cISC4TrafficSimulator* trafficSimulator);

	// True when a map has a sane bucket range and can be walked.
	bool IsUsableMap(const Raw::TunnelMap* map);

	// Registry key for a portal cell: (x << 8) | z, low bytes only.
	uint16_t PackedCellKey(uint32_t x, uint32_t z);

	// Gives the tunnel record of a portal a cost for each travel mode that
	// one of the portal's networks carries. The game uses only the first
	// network type, so a tram in an avenue tunnel gets no usable cost.
	void FixMultiNetworkCosts(
		cISC4TrafficSimulator* trafficSimulator,
		const Endpoint& endpoint,
		cIGZUnknown* tunnel);

	// Installs the hook that keeps the multi-network costs when the game
	// writes a tunnel record again.
	void InstallHooks();

	// Tells the simulator two tunnel occupants were (re)linked and re-solves
	// connectivity over their cells.
	void NotifyLinkedTunnels(
		const Endpoint& first,
		const Endpoint& second,
		cIGZUnknown* firstTunnel,
		cIGZUnknown* secondTunnel);
}
