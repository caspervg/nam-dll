#pragma once

#include "cISC4NetworkOccupant.h"

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string>
#include <vector>

namespace TunnelPortal::Styles
{
	constexpr uint32_t kExemplarType = 0x6534284A;
	constexpr uint32_t kExemplarGroup = 0x4A7B6E40;
	// Version 2 adds mouth height, rotation offset and approach tiles. Older
	// DLLs reject it, so they do not place a FLUP style without its ramp.
	constexpr uint32_t kSchemaVersion = 2;

	// A style is an exemplar in kExemplarGroup. Exemplar Name is the standard
	// 0x00000020 property; the remaining properties are NAM-owned.
	constexpr uint32_t kPropertyExemplarName = 0x00000020;
	constexpr uint32_t kPropertySchemaVersion = 0x4A7B6E41;
	constexpr uint32_t kPropertyNetworkType = 0x4A7B6E42;
	constexpr uint32_t kPropertyTileCount = 0x4A7B6E43;
	constexpr uint32_t kPropertyPortalExemplar0 = 0x4A7B6E44;
	constexpr uint32_t kPropertyPortalExemplar1 = 0x4A7B6E45;
	constexpr uint32_t kPropertyIconGroup = 0x4A7B6E46;
	constexpr uint32_t kPropertyIconInstance = 0x4A7B6E47;
	constexpr uint32_t kPropertyMouthHeight = 0x4A7B6E48;
	constexpr uint32_t kPropertyRotationOffset = 0x4A7B6E49;
	constexpr uint32_t kPropertyApproachExemplars0 = 0x4A7B6E4A;
	constexpr uint32_t kPropertyApproachExemplars1 = 0x4A7B6E4B;

	constexpr size_t kMaxApproachTiles = 4;

	struct Style
	{
		std::string name;
		cISC4NetworkOccupant::eNetworkType networkType = cISC4NetworkOccupant::Road;
		uint8_t tileCount = 1;
		std::array<uint32_t, 2> portalExemplarIds{};
		uint32_t iconGroup = 0;
		uint32_t iconInstance = 0;
		// Height in metres that the mouth-side corners rise, instead of the
		// network's native value. 0 keeps the cell flat (FLUPs).
		std::optional<float> mouthHeight;
		// Quarter turns added to the native piece rotation, for models whose
		// tunnel does not run north at rotation 0.
		uint8_t rotationOffset = 0;
		// Network pieces placed in front of the portal, nearest first, one
		// list per portal tile as portalExemplarIds. They take the portal's
		// rotation. Both lists of a two-tile style have the same length.
		std::array<std::vector<uint32_t>, 2> approachExemplarIds;
		bool useNativeExemplars = false;
	};

	// Enumerates all resolved style exemplars. Invalid exemplars are ignored
	// and logged, so one broken style package cannot disable the selector.
	std::vector<Style> LoadCompatibleStyles(
		cISC4NetworkOccupant::eNetworkType networkType,
		uint8_t tileCount);
}
