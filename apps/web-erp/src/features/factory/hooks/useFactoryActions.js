import { useFactoryDeliveryActions } from './useFactoryDeliveryActions.js';
import { useFactoryOrderActions } from './useFactoryOrderActions.js';

export function useFactoryActions(props) {
  const orderActions = (useFactoryOrderActions ? useFactoryOrderActions(props) : {});
  const deliveryActions = (useFactoryDeliveryActions ? useFactoryDeliveryActions({
    ...props,
    advanceToNextStage: orderActions.advanceToNextStage
  }) : {});

  return {
    ...orderActions,
    ...deliveryActions
  };
}

export default useFactoryActions;
