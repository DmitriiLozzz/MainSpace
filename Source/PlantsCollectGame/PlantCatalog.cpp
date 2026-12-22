#include "PlantCatalog.h"

namespace PlantCatalog
{
namespace
{
	using EE = EPlantElement;
	constexpr EAbilityTarget Foe = EAbilityTarget::Enemy;
	constexpr EAbilityTarget Friend = EAbilityTarget::Ally;

	const FSpeciesInfo SpeciesTable[SpeciesCount] = {
		{ TEXT("Шипохвост"),         EE::Earth, 70, 15, 1, 3 },
		{ TEXT("Лунный мак"),        EE::Shade, 50, 15, 3, 3 },
		{ TEXT("Громовая репа"),     EE::Earth, 80, 13, 1, 3 },
		{ TEXT("Кактус-боксёр"),     EE::Sun,   75, 17, 1, 3 },
		{ TEXT("Сонный папоротник"), EE::Shade, 60, 12, 2, 3 },
		{ TEXT("Медовая роза"),      EE::Sun,   55, 13, 3, 3 },
		{ TEXT("Ледяной чеснок"),    EE::Water, 65, 13, 2, 3 },
		{ TEXT("Огнецвет"),          EE::Sun,   45, 18, 3, 3 },
		{ TEXT("Болотная лилия"),    EE::Water, 60, 14, 3, 3 },
		{ TEXT("Хищный тюльпан"),    EE::Shade, 60, 20, 1, 4 },
		{ TEXT("Каменный мох"),      EE::Earth, 95, 11, 1, 2 },
		{ TEXT("Звёздный лотос"),    EE::Water, 55, 16, 2, 4 },
		// Legendary and mythic only.
		{ TEXT("Мировое древо"),     EE::Earth, 110, 15, 2, 2 },
		{ TEXT("Чёрная орхидея"),    EE::Shade, 60, 22, 3, 4 },
		{ TEXT("Драконий корень"),   EE::Sun,   85, 20, 2, 3 },
		{ TEXT("Слеза океана"),      EE::Water, 75, 18, 4, 3 }
	};

	const FAbilityInfo AbilityTable[AbilityCount] = {
		{ .Name = TEXT("Колючая броня"), .Description = TEXT("Возвращает 30% урона ударившему вплотную") },
		{ .Name = TEXT("Ядовитая пыльца"), .Description = TEXT("Облако 3x3: слабый урон и яд"), .Target = Foe, .Range = 3, .Radius = 1, .Cooldown = 3, .Damage = 0.4f, .Poison = 3 },
		{ .Name = TEXT("Залп семенами"), .Description = TEXT("Сильный дальний выстрел"), .Target = Foe, .Range = 4, .Cooldown = 2, .Damage = 1.4f },
		{ .Name = TEXT("Глубокие корни"), .Description = TEXT("Нельзя сдвинуть, лечится каждый ход") },
		{ .Name = TEXT("Вампирский сок"), .Description = TEXT("Удар вплотную, крадёт здоровье"), .Target = Foe, .Range = 1, .Cooldown = 3, .Damage = 1.3f, .Drain = 0.7f },
		{ .Name = TEXT("Ослепляющий цвет"), .Description = TEXT("Враг пропускает ход"), .Target = Foe, .Range = 3, .Cooldown = 4, .Damage = 0.3f, .Sleep = 1 },
		{ .Name = TEXT("Лечащий нектар"), .Description = TEXT("Сильно лечит союзника или себя"), .Target = Friend, .Range = 3, .Cooldown = 3, .Heal = 1.8f },
		{ .Name = TEXT("Хлёсткая лоза"), .Description = TEXT("Отбрасывает на 2 клетки"), .Target = Foe, .Range = 2, .Cooldown = 2, .Damage = 0.9f, .Push = 2 },
		{ .Name = TEXT("Морозный лист"), .Description = TEXT("Урон, враг 2 хода не ходит"), .Target = Foe, .Range = 3, .Cooldown = 3, .Damage = 0.9f, .Root = 2 },
		{ .Name = TEXT("Искра"), .Description = TEXT("Молния по области 3x3"), .Target = Foe, .Range = 3, .Radius = 1, .Cooldown = 3, .Damage = 0.9f },
		{ .Name = TEXT("Каменная кора"), .Description = TEXT("Получает на 25% меньше урона") },
		{ .Name = TEXT("Споры сна"), .Description = TEXT("Усыпляет врагов в области 3x3"), .Target = Foe, .Range = 2, .Radius = 1, .Cooldown = 5, .Sleep = 1 },
		{ .Name = TEXT("Двойной бутон"), .Description = TEXT("Обычная атака бьёт дважды по 65%") },
		{ .Name = TEXT("Болотный шаг"), .Description = TEXT("+1 ход, ловушки и болото не мешают") },
		{ .Name = TEXT("Солнечный удар"), .Description = TEXT("Очень дальний, с солнечной клетки в 1,5 раза сильнее"), .Target = Foe, .Range = 5, .Cooldown = 3, .Damage = 1.1f },
		{ .Name = TEXT("Лунное сияние"), .Description = TEXT("Лечит союзников рядом с целью, область 3x3"), .Target = Friend, .Range = 3, .Radius = 1, .Cooldown = 4, .Heal = 1.1f },
		{ .Name = TEXT("Липкая смола"), .Description = TEXT("Притягивает и приклеивает"), .Target = Foe, .Range = 4, .Cooldown = 3, .Damage = 0.5f, .Push = -3, .Root = 1 },
		{ .Name = TEXT("Зов пчёл"), .Description = TEXT("Рой на дальней дистанции, область 3x3"), .Target = Foe, .Range = 5, .Radius = 1, .Cooldown = 4, .Damage = 0.8f },
		{ .Name = TEXT("Взрывной плод"), .Description = TEXT("Мощный взрыв 3x3, задевает и своих"), .Target = Foe, .Range = 3, .Radius = 1, .Cooldown = 4, .Damage = 1.6f, .bFriendlyFire = true },
		{ .Name = TEXT("Второе дыхание"), .Description = TEXT("Один раз за бой переживает смертельный удар") },
		{ .Name = TEXT("Тень кроны"), .Description = TEXT("Даёт щит союзнику или себе"), .Target = Friend, .Range = 3, .Cooldown = 3, .Shield = 1.8f },
		{ .Name = TEXT("Цепкие усики"), .Description = TEXT("Притягивает врага к себе, в том числе через ловушки"), .Target = Foe, .Range = 4, .Cooldown = 2, .Damage = 0.9f, .Push = -3 },
		{ .Name = TEXT("Едкая роса"), .Description = TEXT("Урон и долгий яд"), .Target = Foe, .Range = 2, .Cooldown = 3, .Damage = 0.9f, .Poison = 4 },
		{ .Name = TEXT("Последний лепесток"), .Description = TEXT("Погибая, взрывается: 3x3, двойной урон врагам") },
		// Mythic only.
		{ .Name = TEXT("Сверхновая"), .Description = TEXT("МИФ. Выжигает врагов в области 5x5"), .Target = Foe, .Range = 4, .Radius = 2, .Cooldown = 4, .Damage = 1.8f },
		{ .Name = TEXT("Вечная весна"), .Description = TEXT("МИФ. Лечит весь отряд и даёт щиты"), .Target = Friend, .Range = 9, .Radius = 9, .Cooldown = 4, .Heal = 1.8f, .Shield = 1.f },
		{ .Name = TEXT("Королевский приказ"), .Description = TEXT("МИФ. Союзник ходит и действует ещё раз"), .Target = Friend, .Range = 9, .Cooldown = 2, .bRefresh = true }
	};
}

const FSpeciesInfo& Species(int32 Index)
{
	return SpeciesTable[FMath::Clamp(Index, 0, SpeciesCount - 1)];
}

const FAbilityInfo& Ability(int32 Index)
{
	return AbilityTable[FMath::Clamp(Index, 0, AbilityCount - 1)];
}

const TCHAR* ElementName(EPlantElement Element)
{
	switch (Element)
	{
	case EPlantElement::Water: return TEXT("Вода");
	case EPlantElement::Sun: return TEXT("Солнце");
	case EPlantElement::Shade: return TEXT("Тень");
	default: return TEXT("Земля");
	}
}
}
